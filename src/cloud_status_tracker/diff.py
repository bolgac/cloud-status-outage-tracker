"""Outage/recovery/new-incident/latency material change detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .models import IncidentRecord, ProviderStatus

DEFAULT_LATENCY_THRESHOLD_MS: float = 100.0
DEFAULT_LATENCY_THRESHOLD_PCT: float = 0.20


@dataclass
class Snapshot:
    """A single point-in-time view of all providers and incidents."""

    providers: list[ProviderStatus]
    incidents: list[IncidentRecord]
    checked_at: str

    def to_status_json(self) -> dict[str, Any]:
        providers = sorted(self.providers, key=lambda p: p.provider)
        return {
            "updated_at": self.checked_at,
            "checked_at": self.checked_at,
            "count": len(providers),
            "providers": [p.to_dict() for p in providers],
        }

    def to_incidents_json(self) -> dict[str, Any]:
        incidents = sorted(self.incidents, key=lambda i: (i.provider, i.id))
        return {
            "updated_at": self.checked_at,
            "count": len(incidents),
            "incidents": [i.to_dict() for i in incidents],
        }


def _provider_state_key(p: ProviderStatus) -> tuple:
    """A comparison key for meaningful provider state.

    Deliberately excludes ``latency_ms``, ``checked_at``, and ``updated_at``
    so that pure latency jitter does not trigger commits. Latency is compared
    separately in ``_latency_changed`` with its own thresholds.
    """
    return (
        p.provider,
        p.name,
        p.status,
        p.is_available,
        p.incident_count,
        p.active_incident_title,
        tuple(sorted(p.degraded_components)),
    )


def _incident_state_key(i: IncidentRecord) -> tuple:
    """A comparison key for meaningful incident state."""
    return (
        i.id,
        i.provider,
        i.title,
        i.status,
        i.impact,
        tuple(sorted(i.affected_components)),
        i.started_at,
        i.resolved_at,
    )


def _latency_changed(
    prev: float | None,
    curr: float | None,
    threshold_ms: float,
    threshold_pct: float,
) -> bool:
    """Return True if a latency change should be treated as material.

    Behaviour:

    - Both thresholds <= 0 → disabled, always False.
    - Both values None → unchanged, False.
    - One value None and the other not → measurement appeared or
      disappeared, treat as material (True).
    - Both present → compare |delta| against ``max(threshold_ms,
      threshold_pct * prev)``. The change must exceed **both** the absolute
      floor and the relative threshold to be considered material.
    """
    if threshold_ms <= 0 and threshold_pct <= 0:
        return False
    if prev is None and curr is None:
        return False
    if prev is None or curr is None:
        return True

    delta = abs(curr - prev)
    threshold = max(threshold_ms, prev * threshold_pct)
    return delta >= threshold


def has_material_change(
    previous: Snapshot | None,
    current: Snapshot,
    latency_threshold_ms: float = DEFAULT_LATENCY_THRESHOLD_MS,
    latency_threshold_pct: float = DEFAULT_LATENCY_THRESHOLD_PCT,
) -> bool:
    """Return True if any provider or incident state meaningfully changed.

    Material changes are:

    - a provider status or availability flip,
    - a change to the degraded component list,
    - a new, resolved, or modified incident,
    - a provider entering or leaving the dataset,
    - a ``latency_ms`` change exceeding **both** ``latency_threshold_ms`` and
      ``latency_threshold_pct * previous_latency`` (set both thresholds to 0
      to disable latency-based triggering).
    """
    if previous is None:
        return True

    prev_providers = {p.provider: p for p in previous.providers}
    curr_providers = {p.provider: p for p in current.providers}

    if set(prev_providers) != set(curr_providers):
        return True

    for slug, curr_p in curr_providers.items():
        prev_p = prev_providers[slug]
        if _provider_state_key(prev_p) != _provider_state_key(curr_p):
            return True
        if _latency_changed(
            prev_p.latency_ms,
            curr_p.latency_ms,
            latency_threshold_ms,
            latency_threshold_pct,
        ):
            return True

    prev_inc = {i.id: i for i in previous.incidents}
    curr_inc = {i.id: i for i in current.incidents}

    if set(prev_inc) != set(curr_inc):
        return True

    for inc_id, curr_i in curr_inc.items():
        prev_i = prev_inc[inc_id]
        if _incident_state_key(prev_i) != _incident_state_key(curr_i):
            return True

    return False