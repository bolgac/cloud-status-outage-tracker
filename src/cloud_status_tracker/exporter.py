"""Deterministic writer for .json, .min.json, and .csv dataset files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .diff import Snapshot

STATUS_FIELDS: tuple[str, ...] = (
    "provider", "name", "status", "is_available", "latency_ms",
    "incident_count", "active_incident_title", "degraded_components",
    "checked_at", "updated_at",
)

INCIDENT_FIELDS: tuple[str, ...] = (
    "id", "provider", "title", "status", "impact",
    "affected_components", "started_at", "resolved_at", "updated_at",
)


def _dump_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _dump_min_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, separators=(",", ":")) + "\n", encoding="utf-8")


def export_status_json(snapshot: Snapshot, path: Path) -> None:
    _dump_json(path, snapshot.to_status_json())


def export_status_min_json(snapshot: Snapshot, path: Path) -> None:
    _dump_min_json(path, snapshot.to_status_json())


def export_status_csv(snapshot: Snapshot, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    providers = sorted(snapshot.providers, key=lambda p: p.provider)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(STATUS_FIELDS))
        writer.writeheader()
        for p in providers:
            row = p.to_dict()
            row["degraded_components"] = "|".join(row["degraded_components"])
            if row["latency_ms"] is None:
                row["latency_ms"] = ""
            if row["active_incident_title"] is None:
                row["active_incident_title"] = ""
            writer.writerow(row)


def export_incidents_json(snapshot: Snapshot, path: Path) -> None:
    _dump_json(path, snapshot.to_incidents_json())


def export_incidents_csv(snapshot: Snapshot, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    incidents = sorted(snapshot.incidents, key=lambda i: (i.provider, i.id))
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(INCIDENT_FIELDS))
        writer.writeheader()
        for inc in incidents:
            row = inc.to_dict()
            row["affected_components"] = "|".join(row["affected_components"])
            if row["started_at"] is None:
                row["started_at"] = ""
            if row["resolved_at"] is None:
                row["resolved_at"] = ""
            writer.writerow(row)


def export_all(snapshot: Snapshot, output_dir: Path) -> list[Path]:
    """Write all five dataset files and return the written paths."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, fn in (
        ("status.json", export_status_json),
        ("status.min.json", export_status_min_json),
        ("status.csv", export_status_csv),
        ("incidents.json", export_incidents_json),
        ("incidents.csv", export_incidents_csv),
    ):
        target = output_dir / name
        fn(snapshot, target)
        written.append(target)
    return written