"""Outage/recovery/new-incident material change detection."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .models import IncidentRecord, ProviderStatus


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
    so that pure latency jitter does not trigger commits.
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


def has_material_change(previous: Snapshot | None, current: Snapshot) -> bool:
    """Return True if any provider or incident state meaningfully changed.

    Meaningful changes are:

      - a provider status or availability flip
      - a change to the degraded component list
      - a new, resolved, or modified incident
      - a provider entering or leaving the dataset

    Latency-only jitter is *not* considered a change.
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

    prev_inc = {i.id: i for i in previous.incidents}
    curr_inc = {i.id: i for i in current.incidents}

    if set(prev_inc) != set(curr_inc):
        return True

    for inc_id, curr_i in curr_inc.items():
        prev_i = prev_inc[inc_id]
        if _incident_state_key(prev_i) != _incident_state_key(curr_i):
            return True

    return False