"""Unittest suite for collector parsing, normalization, and error isolation."""

from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from src.cloud_status_tracker import collector as collector_module
from src.cloud_status_tracker.collector import (
    _is_pop_location,
    _parse_statuspage_v2,
    check_all,
    check_provider,
)
from src.cloud_status_tracker.sources import ProviderSource


def _source(slug: str = "test", kind: str = "statuspage_v2") -> ProviderSource:
    return ProviderSource(
        slug=slug,
        name=slug.title(),
        url=f"https://{slug}.test/api",
        kind=kind,
    )


def _statuspage(indicator: str = "none", components=None, incidents=None) -> dict:
    return {
        "page": {"id": "test", "name": "Test"},
        "status": {"indicator": indicator, "description": indicator},
        "components": components or [],
        "incidents": incidents or [],
    }


class StatuspageParserTestCase(unittest.TestCase):
    def test_operational(self):
        src = _source()
        payload = _statuspage(
            indicator="none",
            components=[
                {"name": "API", "status": "operational"},
                {"name": "Dashboard", "status": "operational"},
            ],
        )
        provider, incidents = _parse_statuspage_v2(payload, src, "2025-01-01T00:00:00Z")
        self.assertEqual(provider.status, "operational")
        self.assertTrue(provider.is_available)
        self.assertEqual(provider.degraded_components, [])
        self.assertEqual(provider.incident_count, 0)
        self.assertIsNone(provider.active_incident_title)
        self.assertEqual(incidents, [])

    def test_degraded_component(self):
        src = _source()
        payload = _statuspage(
            indicator="minor",
            components=[
                {"name": "API", "status": "degraded_performance"},
                {"name": "Dashboard", "status": "operational"},
            ],
        )
        provider, _ = _parse_statuspage_v2(payload, src, "2025-01-01T00:00:00Z")
        self.assertEqual(provider.status, "degraded_performance")
        self.assertFalse(provider.is_available)
        self.assertEqual(provider.degraded_components, ["API"])

    def test_groups_are_ignored(self):
        src = _source()
        payload = _statuspage(
            indicator="none",
            components=[
                {"name": "Group", "status": "major_outage", "group": True},
                {"name": "API", "status": "operational", "group": False},
            ],
        )
        provider, _ = _parse_statuspage_v2(payload, src, "2025-01-01T00:00:00Z")
        self.assertEqual(provider.degraded_components, [])

    def test_under_maintenance_maps_to_maintenance(self):
        src = _source()
        payload = _statuspage(
            indicator="none",
            components=[{"name": "API", "status": "under_maintenance"}],
        )
        provider, _ = _parse_statuspage_v2(payload, src, "2025-01-01T00:00:00Z")
        self.assertIn("API", provider.degraded_components)

    def test_pop_locations_are_filtered_out(self):
        src = _source()
        payload = _statuspage(
            indicator="minor",
            components=[
                {"name": "São Paulo, Brazil - (GRU)", "status": "degraded_performance"},
                {
                    "name": "Albuquerque, United States - (ABQ)",
                    "status": "degraded_performance",
                },
                {"name": "Kaohsiung City - (KHH)", "status": "degraded_performance"},
                {"name": "Workers", "status": "degraded_performance"},
                {"name": "Queues", "status": "operational"},
                {"name": "API", "status": "operational"},
            ],
        )
        provider, _ = _parse_statuspage_v2(payload, src, "2025-01-01T00:00:00Z")
        self.assertEqual(provider.degraded_components, ["Workers"])

    def test_pop_location_detection(self):
        # Matches: "City, Country - (IATA)"
        self.assertTrue(_is_pop_location("Albuquerque, United States - (ABQ)"))
        self.assertTrue(_is_pop_location("São Paulo, Brazil - (GRU)"))
        self.assertTrue(_is_pop_location("Kaohsiung City - (KHH)"))

        # Does not match: product names
        self.assertFalse(_is_pop_location("Workers"))
        self.assertFalse(_is_pop_location("API"))
        self.assertFalse(_is_pop_location("WARP"))

        # Does not match: malformed codes
        self.assertFalse(_is_pop_location("API - (US)"))      # 2 letters
        self.assertFalse(_is_pop_location("API - (USAA)"))    # 4 letters
        self.assertFalse(_is_pop_location("API - (abc)"))     # lowercase
        self.assertFalse(_is_pop_location("API-(ABC)"))       # no spaces around dash

    def test_with_active_incident(self):
        src = _source()
        payload = _statuspage(
            indicator="major",
            components=[{"name": "API", "status": "major_outage"}],
            incidents=[
                {
                    "id": "inc-1",
                    "name": "API outage",
                    "status": "investigating",
                    "impact": "major",
                    "components": [{"name": "API", "id": "api"}],
                    "created_at": "2025-01-01T00:00:00Z",
                    "updated_at": "2025-01-01T00:00:00Z",
                    "resolved_at": None,
                }
            ],
        )
        provider, incidents = _parse_statuspage_v2(payload, src, "2025-01-01T00:00:00Z")
        self.assertEqual(provider.status, "major_outage")
        self.assertEqual(provider.incident_count, 1)
        self.assertEqual(provider.active_incident_title, "API outage")
        self.assertFalse(provider.is_available)
        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0].id, "inc-1")
        self.assertEqual(incidents[0].status, "investigating")
        self.assertEqual(incidents[0].affected_components, ["API"])

    def test_resolved_incident_not_counted_as_active(self):
        src = _source()
        payload = _statuspage(
            indicator="none",
            incidents=[
                {
                    "id": "inc-1",
                    "name": "Old thing",
                    "status": "resolved",
                    "impact": "minor",
                    "components": [],
                    "created_at": "2025-01-01T00:00:00Z",
                    "updated_at": "2025-01-01T01:00:00Z",
                    "resolved_at": "2025-01-01T01:00:00Z",
                }
            ],
        )
        provider, incidents = _parse_statuspage_v2(payload, src, "2025-01-01T02:00:00Z")
        self.assertEqual(provider.incident_count, 0)
        self.assertIsNone(provider.active_incident_title)
        self.assertTrue(provider.is_available)
        self.assertEqual(len(incidents), 1)
        self.assertEqual(incidents[0].status, "resolved")
        self.assertEqual(incidents[0].resolved_at, "2025-01-01T01:00:00Z")


class CollectorIsolationTestCase(unittest.TestCase):
    def test_check_provider_isolates_network_errors(self):
        src = _source()
        with patch.object(
            collector_module, "_http_get", side_effect=TimeoutError("boom")
        ):
            provider, incidents = check_provider(src, timeout=0.1)
        self.assertEqual(provider.status, "unknown")
        self.assertFalse(provider.is_available)
        self.assertEqual(incidents, [])

    def test_check_all_isolates_per_provider_failures(self):
        sources = [
            ProviderSource(
                slug="broken",
                name="Broken",
                url="https://broken.test/api",
                kind="statuspage_v2",
            ),
            ProviderSource(
                slug="good",
                name="Good",
                url="https://good.test/api",
                kind="statuspage_v2",
            ),
        ]

        def fake_http_get(url, timeout, user_agent):
            if "broken.test" in url:
                raise ConnectionError("nope")
            payload = _statuspage(indicator="none")
            return json.dumps(payload).encode("utf-8"), 5.0, 200

        with patch.object(
            collector_module, "_http_get", side_effect=fake_http_get
        ):
            providers, incidents = check_all(sources, timeout=1.0)

        self.assertEqual(len(providers), 2)
        by_slug = {p.provider: p for p in providers}
        self.assertEqual(by_slug["broken"].status, "unknown")
        self.assertFalse(by_slug["broken"].is_available)
        self.assertEqual(by_slug["good"].status, "operational")
        self.assertTrue(by_slug["good"].is_available)
        self.assertEqual(incidents, [])

    def test_http_probe_200_is_operational(self):
        src = ProviderSource(
            slug="probe", name="Probe", url="https://probe.test/", kind="http_probe"
        )
        with patch.object(
            collector_module, "_http_get", return_value=(b"ok", 42.5, 200)
        ):
            provider, incidents = check_provider(src, timeout=1.0)
        self.assertEqual(provider.status, "operational")
        self.assertTrue(provider.is_available)
        self.assertEqual(provider.latency_ms, 42.5)
        self.assertEqual(incidents, [])

    def test_http_probe_500_is_outage(self):
        src = ProviderSource(
            slug="probe", name="Probe", url="https://probe.test/", kind="http_probe"
        )
        with patch.object(
            collector_module, "_http_get", return_value=(b"err", 12.3, 500)
        ):
            provider, _ = check_provider(src, timeout=1.0)
        self.assertEqual(provider.status, "major_outage")
        self.assertFalse(provider.is_available)


if __name__ == "__main__":
    unittest.main()