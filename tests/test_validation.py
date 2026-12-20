"""Unittest suite for schema validation and deterministic export formats."""

from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.cloud_status_tracker.diff import Snapshot
from src.cloud_status_tracker.exporter import export_all
from src.cloud_status_tracker.models import IncidentRecord, ProviderStatus
from src.cloud_status_tracker.validation import (
    validate_incidents_payload,
    validate_status_payload,
)


def _snapshot() -> Snapshot:
    providers = [
        ProviderStatus(
            provider="github",
            name="GitHub",
            status="operational",
            is_available=True,
            latency_ms=123.45,
            incident_count=0,
            active_incident_title=None,
            degraded_components=[],
            checked_at="2025-01-01T00:00:00Z",
            updated_at="2025-01-01T00:00:00Z",
        ),
        ProviderStatus(
            provider="cloudflare",
            name="Cloudflare",
            status="degraded_performance",
            is_available=False,
            latency_ms=200.0,
            incident_count=1,
            active_incident_title="Slow API",
            degraded_components=["API", "Dashboard"],
            checked_at="2025-01-01T00:00:00Z",
            updated_at="2025-01-01T00:00:00Z",
        ),
    ]
    incidents = [
        IncidentRecord(
            id="cf-1",
            provider="cloudflare",
            title="Slow API",
            status="investigating",
            impact="minor",
            affected_components=["API"],
            started_at="2025-01-01T00:00:00Z",
            resolved_at=None,
            updated_at="2025-01-01T00:00:00Z",
        )
    ]
    return Snapshot(
        providers=providers,
        incidents=incidents,
        checked_at="2025-01-01T00:00:00Z",
    )


class ValidationTestCase(unittest.TestCase):
    def test_valid_status_payload_passes(self):
        self.assertEqual(validate_status_payload(_snapshot().to_status_json()), [])

    def test_valid_incidents_payload_passes(self):
        self.assertEqual(
            validate_incidents_payload(_snapshot().to_incidents_json()), []
        )

    def test_missing_count_is_detected(self):
        payload = _snapshot().to_status_json()
        del payload["count"]
        errors = validate_status_payload(payload)
        self.assertTrue(any("count" in e for e in errors), errors)

    def test_count_mismatch_is_detected(self):
        payload = _snapshot().to_status_json()
        payload["count"] = 999
        errors = validate_status_payload(payload)
        self.assertTrue(any("count" in e for e in errors), errors)

    def test_noncanonical_status_is_detected(self):
        payload = _snapshot().to_status_json()
        payload["providers"][0]["status"] = "weird_status"
        errors = validate_status_payload(payload)
        self.assertTrue(any("status" in e for e in errors), errors)

    def test_bad_timestamp_is_detected(self):
        payload = _snapshot().to_status_json()
        payload["checked_at"] = "not-a-timestamp"
        errors = validate_status_payload(payload)
        self.assertTrue(any("checked_at" in e for e in errors), errors)

    def test_incident_missing_fields_detected(self):
        payload = _snapshot().to_incidents_json()
        del payload["incidents"][0]["title"]
        errors = validate_incidents_payload(payload)
        self.assertTrue(any("missing keys" in e for e in errors), errors)


class ExportTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_export_all_writes_all_five_files(self):
        written = export_all(_snapshot(), self.tmp_path)
        names = {p.name for p in written}
        self.assertEqual(
            names,
            {
                "status.json",
                "status.min.json",
                "status.csv",
                "incidents.json",
                "incidents.csv",
            },
        )
        for path in written:
            self.assertTrue(path.exists())
            self.assertGreater(path.stat().st_size, 0)

    def test_export_is_deterministic_and_sorted(self):
        export_all(_snapshot(), self.tmp_path)
        data = json.loads(
            (self.tmp_path / "status.json").read_text(encoding="utf-8")
        )
        providers = [p["provider"] for p in data["providers"]]
        self.assertEqual(providers, sorted(providers))

    def test_export_csv_pipe_separates_lists(self):
        export_all(_snapshot(), self.tmp_path)
        with (self.tmp_path / "status.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        cf = next(r for r in rows if r["provider"] == "cloudflare")
        self.assertEqual(cf["degraded_components"], "API|Dashboard")

        with (self.tmp_path / "incidents.csv").open(encoding="utf-8") as f:
            inc_rows = list(csv.DictReader(f))
        self.assertEqual(len(inc_rows), 1)
        self.assertEqual(inc_rows[0]["affected_components"], "API")

    def test_export_csv_nulls_render_as_empty(self):
        export_all(_snapshot(), self.tmp_path)
        with (self.tmp_path / "status.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        gh = next(r for r in rows if r["provider"] == "github")
        self.assertEqual(gh["active_incident_title"], "")

        with (self.tmp_path / "incidents.csv").open(encoding="utf-8") as f:
            inc_rows = list(csv.DictReader(f))
        self.assertEqual(inc_rows[0]["resolved_at"], "")

    def test_min_json_is_minified(self):
        export_all(_snapshot(), self.tmp_path)
        text = (self.tmp_path / "status.min.json").read_text(encoding="utf-8")
        self.assertIn('"providers":[', text)
        self.assertNotIn(": ", text)


if __name__ == "__main__":
    unittest.main()