"""Provider & component status fetcher with per-provider error isolation.

Every provider probe is wrapped in its own try/except handler with an explicit
timeout and custom User-Agent. A failure for one provider never aborts the run;
the provider is reported with ``status="unknown"`` and ``is_available=False``.
"""

from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any

from .models import (
    IncidentRecord,
    ProviderStatus,
    normalize_indicator,
    normalize_status,
    utc_now_iso,
)
from .sources import DEFAULT_USER_AGENT, PROVIDER_SOURCES, ProviderSource

logger = logging.getLogger(__name__)


def _http_get(url: str, timeout: float, user_agent: str) -> tuple[bytes, float, int]:
    """Perform an HTTP GET. Returns (body, latency_ms, status_code).

    HTTP errors are captured and returned with their status code so callers
    can decide how to treat them (probe vs. API).
    """
    start = time.monotonic()
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json, application/xml, text/xml, */*",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read()
            status = resp.status
    except urllib.error.HTTPError as exc:
        body = exc.read() if hasattr(exc, "read") else b""
        status = exc.code
    latency_ms = round((time.monotonic() - start) * 1000.0, 2)
    return body, latency_ms, status


def _normalize_timestamp(value: str | None) -> str | None:
    """Normalize an ISO-8601-ish timestamp to ``YYYY-MM-DDTHH:MM:SSZ``."""
    if not value:
        return None
    try:
        s = value.strip()
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError):
        return None


_POP_LOCATION_RE = re.compile(r"\s+-\s+\([A-Z]{3}\)$")


def _is_pop_location(name: str) -> bool:
    """Return True if ``name`` looks like a Statuspage PoP location.

    Matches names that end with `` - (XXX)`` where ``XXX`` is exactly three
    uppercase ASCII letters — the IATA-style airport code convention used by
    Statuspage instances such as Cloudflare's. Product components
    (``Workers``, ``Queues``, ``WARP``, ``API`` ...) do not match, so they
    are kept as-is.
    """
    return bool(_POP_LOCATION_RE.search(name))


def _parse_statuspage_v2(
    payload: dict[str, Any],
    source: ProviderSource,
    checked_at: str,
) -> tuple[ProviderStatus, list[IncidentRecord]]:
    """Parse a Statuspage.io v2 ``summary.json`` payload."""
    status_block = payload.get("status") or {}
    if not isinstance(status_block, dict):
        status_block = {}
    indicator = status_block.get("indicator")
    provider_status = normalize_indicator(indicator)

    # ---- components ---------------------------------------------------
    components = payload.get("components") or []
    if not isinstance(components, list):
        components = []

    degraded: list[str] = []
    for comp in components:
        if not isinstance(comp, dict):
            continue
        if comp.get("group"):
            continue
        raw = comp.get("status")
        if not raw:
            continue
        comp_status = normalize_status(raw)
        if comp_status == "operational":
            continue
        name = str(comp.get("name") or comp.get("id") or "unknown")
        if _is_pop_location(name):
            continue
        degraded.append(name)

    # ---- incidents ----------------------------------------------------
    incidents_raw = payload.get("incidents") or []
    if not isinstance(incidents_raw, list):
        incidents_raw = []

    incidents: list[IncidentRecord] = []
    active_titles: list[str] = []

    for inc in incidents_raw:
        if not isinstance(inc, dict):
            continue
        inc_id = str(inc.get("id") or "")
        inc_name = str(inc.get("name") or "Unknown incident")
        inc_status = str(inc.get("status") or "unknown").lower()
        inc_impact = str(inc.get("impact") or "none").lower()

        affected_raw = inc.get("components") or []
        affected: list[str] = []
        if isinstance(affected_raw, list):
            for c in affected_raw:
                if isinstance(c, dict):
                    name = c.get("name") or c.get("id")
                    if name:
                        affected.append(str(name))

        incidents.append(
            IncidentRecord(
                id=inc_id or f"{source.slug}-{len(incidents)}",
                provider=source.slug,
                title=inc_name,
                status=inc_status,
                impact=inc_impact,
                affected_components=affected,
                started_at=_normalize_timestamp(inc.get("created_at")),
                resolved_at=_normalize_timestamp(inc.get("resolved_at")),
                updated_at=_normalize_timestamp(inc.get("updated_at")) or checked_at,
            )
        )
        if inc_status != "resolved":
            active_titles.append(inc_name)

    active_count = len(active_titles)
    is_available = provider_status == "operational" and active_count == 0

    provider = ProviderStatus(
        provider=source.slug,
        name=source.name,
        status=provider_status,
        is_available=is_available,
        latency_ms=None,  # filled by caller
        incident_count=active_count,
        active_incident_title=active_titles[0] if active_titles else None,
        degraded_components=degraded,
        checked_at=checked_at,
        updated_at=checked_at,
    )
    return provider, incidents


def _parse_http_probe(
    latency_ms: float,
    status_code: int,
    source: ProviderSource,
    checked_at: str,
) -> tuple[ProviderStatus, list[IncidentRecord]]:
    """Interpret an HTTP reachability probe.

    Any 2xx/3xx is treated as operational; other codes are severe outages.
    """
    ok = 200 <= status_code < 400
    status = "operational" if ok else "major_outage"
    provider = ProviderStatus(
        provider=source.slug,
        name=source.name,
        status=status,
        is_available=ok,
        latency_ms=latency_ms,
        incident_count=0,
        active_incident_title=None,
        degraded_components=[],
        checked_at=checked_at,
        updated_at=checked_at,
    )
    return provider, []


def _xml_text(el: ET.Element | None) -> str | None:
    if el is None:
        return None
    text = (el.text or "").strip()
    return text or None


def _parse_rss(
    xml_text: str,
    source: ProviderSource,
    checked_at: str,
) -> tuple[ProviderStatus, list[IncidentRecord]]:
    """Best-effort RSS/Atom incident extraction.

    Feed semantics vary wildly between providers, so this parser only extracts
    recent items as incidents with a heuristic status. It is provided for
    extensibility — no current provider uses ``kind="rss"`` by default.
    """
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        logger.warning("RSS parse error for %s: %s", source.slug, exc)
        return (
            ProviderStatus(
                provider=source.slug,
                name=source.name,
                status="unknown",
                is_available=False,
                checked_at=checked_at,
                updated_at=checked_at,
            ),
            [],
        )

    items = root.findall(".//item")
    if not items:
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        items = root.findall(".//atom:entry", ns)

    incidents: list[IncidentRecord] = []
    for item in items:
        title = _xml_text(item.find("title"))
        if not title:
            continue
        guid = _xml_text(item.find("guid")) or title
        pub_date = _xml_text(item.find("pubDate"))
        incidents.append(
            IncidentRecord(
                id=str(guid),
                provider=source.slug,
                title=title,
                status="unknown",
                impact="none",
                affected_components=[],
                started_at=_normalize_timestamp(pub_date) if pub_date else None,
                resolved_at=None,
                updated_at=checked_at,
            )
        )

    status = "degraded_performance" if incidents else "operational"
    provider = ProviderStatus(
        provider=source.slug,
        name=source.name,
        status=status,
        is_available=status == "operational",
        latency_ms=None,
        incident_count=len(incidents),
        active_incident_title=incidents[0].title if incidents else None,
        degraded_components=[],
        checked_at=checked_at,
        updated_at=checked_at,
    )
    return provider, incidents


def check_provider(
    source: ProviderSource,
    timeout: float | None = None,
) -> tuple[ProviderStatus, list[IncidentRecord]]:
    """Check a single provider source. Never raises."""
    checked_at = utc_now_iso()
    t = timeout if timeout is not None else source.timeout
    ua = source.user_agent or DEFAULT_USER_AGENT

    try:
        body, latency_ms, status_code = _http_get(source.url, t, ua)

        if source.kind == "statuspage_v2":
            if status_code >= 400:
                raise RuntimeError(f"HTTP {status_code} from {source.url}")
            payload = json.loads(body.decode("utf-8"))
            provider, incidents = _parse_statuspage_v2(payload, source, checked_at)
            provider.latency_ms = latency_ms
            return provider, incidents

        if source.kind == "http_probe":
            return _parse_http_probe(latency_ms, status_code, source, checked_at)

        if source.kind == "rss":
            if status_code >= 400:
                raise RuntimeError(f"HTTP {status_code} from {source.url}")
            return _parse_rss(body.decode("utf-8", errors="replace"), source, checked_at)

        raise ValueError(f"Unsupported source kind: {source.kind!r}")

    except Exception as exc:  # noqa: BLE001 — isolation is intentional
        logger.warning(
            "Provider check failed for %s (%s): %s: %s",
            source.slug,
            source.name,
            type(exc).__name__,
            exc,
        )
        fallback = ProviderStatus(
            provider=source.slug,
            name=source.name,
            status="unknown",
            is_available=False,
            latency_ms=None,
            incident_count=0,
            active_incident_title=None,
            degraded_components=[],
            checked_at=checked_at,
            updated_at=checked_at,
        )
        return fallback, []


def check_all(
    sources: list[ProviderSource] | tuple[ProviderSource, ...] | None = None,
    timeout: float | None = None,
) -> tuple[list[ProviderStatus], list[IncidentRecord]]:
    """Check every provider source, isolating per-provider failures."""
    chosen = list(sources) if sources is not None else list(PROVIDER_SOURCES)
    providers: list[ProviderStatus] = []
    incidents: list[IncidentRecord] = []

    for source in chosen:
        provider, source_incidents = check_provider(source, timeout=timeout)
        providers.append(provider)
        incidents.extend(source_incidents)

    return providers, incidents