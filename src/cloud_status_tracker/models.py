"""Data models, canonical status normalization, and UTC timestamp helpers."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

CANONICAL_STATUSES: tuple[str, ...] = (
    "operational",
    "degraded_performance",
    "partial_outage",
    "major_outage",
    "maintenance",
    "unknown",
)

# Statuspage page-level indicator -> canonical provider status
STATUSPAGE_INDICATOR_MAP: dict[str, str] = {
    "none": "operational",
    "minor": "degraded_performance",
    "major": "major_outage",
    "critical": "major_outage",
}

# Statuspage component status -> canonical status
STATUSPAGE_COMPONENT_STATUS_MAP: dict[str, str] = {
    "operational": "operational",
    "degraded_performance": "degraded_performance",
    "partial_outage": "partial_outage",
    "major_outage": "major_outage",
    "under_maintenance": "maintenance",
    "maintenance": "maintenance",
}


def utc_now_iso() -> str:
    """Return current UTC time as ISO-8601 string ending in 'Z'."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def normalize_status(value: str | None) -> str:
    """Normalize any component status string into a canonical status."""
    if not value:
        return "unknown"
    v = value.strip().lower()
    if v in CANONICAL_STATUSES:
        return v
    mapped = STATUSPAGE_COMPONENT_STATUS_MAP.get(v)
    if mapped:
        return mapped
    return "unknown"


def normalize_indicator(value: str | None) -> str:
    """Normalize a Statuspage page-level indicator into a canonical status."""
    if not value:
        return "unknown"
    v = value.strip().lower()
    return STATUSPAGE_INDICATOR_MAP.get(v, "unknown")


@dataclass
class ProviderStatus:
    """Normalized status for a single cloud provider."""

    provider: str
    name: str
    status: str = "unknown"
    is_available: bool = False
    latency_ms: float | None = None
    incident_count: int = 0
    active_incident_title: str | None = None
    degraded_components: list[str] = field(default_factory=list)
    checked_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provider": self.provider,
            "name": self.name,
            "status": self.status,
            "is_available": self.is_available,
            "latency_ms": self.latency_ms,
            "incident_count": self.incident_count,
            "active_incident_title": self.active_incident_title,
            "degraded_components": list(self.degraded_components),
            "checked_at": self.checked_at,
            "updated_at": self.updated_at,
        }


@dataclass
class IncidentRecord:
    """Normalized incident record for a single provider incident."""

    id: str
    provider: str
    title: str
    status: str = "unknown"
    impact: str = "none"
    affected_components: list[str] = field(default_factory=list)
    started_at: str | None = None
    resolved_at: str | None = None
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "provider": self.provider,
            "title": self.title,
            "status": self.status,
            "impact": self.impact,
            "affected_components": list(self.affected_components),
            "started_at": self.started_at,
            "resolved_at": self.resolved_at,
            "updated_at": self.updated_at,
        }