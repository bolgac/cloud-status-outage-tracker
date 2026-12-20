"""Strict payload validator matching status.schema.json & incidents.schema.json."""

from __future__ import annotations

import re
from typing import Any

from .models import CANONICAL_STATUSES

_ISO_Z_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")


def _is_iso_z(value: Any) -> bool:
    return isinstance(value, str) and bool(_ISO_Z_RE.match(value))


def validate_status_payload(payload: dict[str, Any]) -> list[str]:
    """Return a list of validation error strings (empty means valid)."""
    errors: list[str] = []

    required_top = {"updated_at", "checked_at", "count", "providers"}
    missing_top = required_top - set(payload)
    if missing_top:
        return [f"Missing top-level keys: {sorted(missing_top)}"]

    if not _is_iso_z(payload["updated_at"]):
        errors.append("updated_at is not a valid ISO-8601 UTC timestamp")
    if not _is_iso_z(payload["checked_at"]):
        errors.append("checked_at is not a valid ISO-8601 UTC timestamp")

    providers = payload["providers"]
    if not isinstance(providers, list):
        return errors + ["providers must be a list"]

    if payload["count"] != len(providers):
        errors.append(
            f"count ({payload['count']}) does not match providers length ({len(providers)})"
        )

    required_provider = {
        "provider", "name", "status", "is_available", "latency_ms",
        "incident_count", "active_incident_title", "degraded_components",
        "checked_at", "updated_at",
    }

    for idx, p in enumerate(providers):
        if not isinstance(p, dict):
            errors.append(f"providers[{idx}] is not an object")
            continue
        missing = required_provider - set(p)
        if missing:
            errors.append(f"providers[{idx}] missing keys: {sorted(missing)}")
            continue

        if not isinstance(p["provider"], str) or not p["provider"]:
            errors.append(f"providers[{idx}].provider must be a non-empty string")
        if not isinstance(p["name"], str) or not p["name"]:
            errors.append(f"providers[{idx}].name must be a non-empty string")
        if p["status"] not in CANONICAL_STATUSES:
            errors.append(
                f"providers[{idx}].status={p['status']!r} is not a canonical status"
            )
        if not isinstance(p["is_available"], bool):
            errors.append(f"providers[{idx}].is_available must be a boolean")
        if p["latency_ms"] is not None and not isinstance(p["latency_ms"], (int, float)):
            errors.append(f"providers[{idx}].latency_ms must be a number or null")
        if not isinstance(p["incident_count"], int) or isinstance(p["incident_count"], bool):
            errors.append(f"providers[{idx}].incident_count must be an integer")
        elif p["incident_count"] < 0:
            errors.append(f"providers[{idx}].incident_count must be >= 0")
        if p["active_incident_title"] is not None and not isinstance(
            p["active_incident_title"], str
        ):
            errors.append(f"providers[{idx}].active_incident_title must be a string or null")
        if not isinstance(p["degraded_components"], list):
            errors.append(f"providers[{idx}].degraded_components must be a list")
        else:
            for c_idx, c in enumerate(p["degraded_components"]):
                if not isinstance(c, str):
                    errors.append(
                        f"providers[{idx}].degraded_components[{c_idx}] must be a string"
                    )
        if not _is_iso_z(p["checked_at"]):
            errors.append(f"providers[{idx}].checked_at is not a valid ISO-8601 UTC timestamp")
        if not _is_iso_z(p["updated_at"]):
            errors.append(f"providers[{idx}].updated_at is not a valid ISO-8601 UTC timestamp")

    return errors


def validate_incidents_payload(payload: dict[str, Any]) -> list[str]:
    """Return a list of validation error strings (empty means valid)."""
    errors: list[str] = []

    required_top = {"updated_at", "count", "incidents"}
    missing_top = required_top - set(payload)
    if missing_top:
        return [f"Missing top-level keys: {sorted(missing_top)}"]

    if not _is_iso_z(payload["updated_at"]):
        errors.append("updated_at is not a valid ISO-8601 UTC timestamp")

    incidents = payload["incidents"]
    if not isinstance(incidents, list):
        return errors + ["incidents must be a list"]

    if payload["count"] != len(incidents):
        errors.append(
            f"count ({payload['count']}) does not match incidents length ({len(incidents)})"
        )

    required_incident = {
        "id", "provider", "title", "status", "impact",
        "affected_components", "started_at", "resolved_at", "updated_at",
    }

    for idx, inc in enumerate(incidents):
        if not isinstance(inc, dict):
            errors.append(f"incidents[{idx}] is not an object")
            continue
        missing = required_incident - set(inc)
        if missing:
            errors.append(f"incidents[{idx}] missing keys: {sorted(missing)}")
            continue

        if not isinstance(inc["id"], str) or not inc["id"]:
            errors.append(f"incidents[{idx}].id must be a non-empty string")
        if not isinstance(inc["provider"], str) or not inc["provider"]:
            errors.append(f"incidents[{idx}].provider must be a non-empty string")
        if not isinstance(inc["title"], str):
            errors.append(f"incidents[{idx}].title must be a string")
        if not isinstance(inc["status"], str):
            errors.append(f"incidents[{idx}].status must be a string")
        if not isinstance(inc["impact"], str):
            errors.append(f"incidents[{idx}].impact must be a string")
        if not isinstance(inc["affected_components"], list):
            errors.append(f"incidents[{idx}].affected_components must be a list")
        else:
            for c_idx, c in enumerate(inc["affected_components"]):
                if not isinstance(c, str):
                    errors.append(
                        f"incidents[{idx}].affected_components[{c_idx}] must be a string"
                    )
        if inc["started_at"] is not None and not isinstance(inc["started_at"], str):
            errors.append(f"incidents[{idx}].started_at must be a string or null")
        if inc["resolved_at"] is not None and not isinstance(inc["resolved_at"], str):
            errors.append(f"incidents[{idx}].resolved_at must be a string or null")
        if not _is_iso_z(inc["updated_at"]):
            errors.append(f"incidents[{idx}].updated_at is not a valid ISO-8601 UTC timestamp")

    return errors