"""Explicit, configurable provider source registry.

Each provider is represented as a `ProviderSource` with a `kind` discriminator
that decides how the payload is parsed:

  - ``statuspage_v2`` — Statuspage.io v2 summary JSON
  - ``http_probe``    — Reachability check (HTTP GET) measuring latency
  - ``rss``           — RSS / Atom feed (best-effort incident extraction)

New providers can be added without touching the collector by appending entries
to ``PROVIDER_SOURCES``.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_USER_AGENT = (
    "cloud-status-outage-tracker/1.0.0 "
    "(+https://github.com/bolgac/cloud-status-outage-tracker)"
)


@dataclass(frozen=True)
class ProviderSource:
    """Configuration for a single cloud provider status source."""

    slug: str
    name: str
    url: str
    kind: str  # "statuspage_v2" | "http_probe" | "rss"
    fallback_url: str | None = None
    timeout: float = 10.0
    user_agent: str = DEFAULT_USER_AGENT


PROVIDER_SOURCES: tuple[ProviderSource, ...] = (
    ProviderSource(
        slug="cloudflare",
        name="Cloudflare",
        url="https://www.cloudflarestatus.com/api/v2/summary.json",
        kind="statuspage_v2",
    ),
    ProviderSource(
        slug="github",
        name="GitHub",
        url="https://www.githubstatus.com/api/v2/summary.json",
        kind="statuspage_v2",
    ),
    ProviderSource(
        slug="vercel",
        name="Vercel",
        url="https://www.vercel-status.com/api/v2/summary.json",
        kind="statuspage_v2",
    ),
    ProviderSource(
        slug="supabase",
        name="Supabase",
        url="https://status.supabase.com/api/v2/summary.json",
        kind="statuspage_v2",
    ),
    ProviderSource(
        slug="hetzner",
        name="Hetzner",
        url="https://status.hetzner.com/",
        kind="http_probe",
        fallback_url="https://status.hetzner.com/en/feed",
    ),
)


def get_source(slug: str) -> ProviderSource | None:
    """Return the registered source for a provider slug, or None."""
    for source in PROVIDER_SOURCES:
        if source.slug == slug:
            return source
    return None