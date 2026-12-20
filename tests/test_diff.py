"""Unittest suite for material change detection logic."""

from __future__ import annotations

import unittest

from src.cloud_status_tracker.diff import Snapshot, has_material_change
from src.cloud_status_tracker.models import IncidentRecord, ProviderStatus


def _provider(
    slug: str = "a",
    status: str = "operational",
    is_available: bool = True,
    incidents: int = 0,
    title: str | None = None,
    degraded: list[str] | None = None,
    latency: float | None = 50.0,
) -> ProviderStatus:
    return ProviderStatus(
        provider=slug,
        name=slug.title(),
        status=status,
        is_available=is_available,
        latency_ms=latency,
        incident_count=incidents,
        active_incident_title=title,
        degraded_components=degraded or [],
        checked_at="2025-01-01T00:00:00Z",
        updated_at="2025-01-01T00:00:00Z",
    )


def _incident(id: str = "i1", status: str = "investigating") -> IncidentRecord:
    return IncidentRecord(
        id=id,
        provider="a",
        title="Something broke",
        status=status,
        impact="major",
        affected_components=["API"],
        started_at="2025-01-01T00:00:00Z",
        resolved_at=None,
        updated_at="2025-01-01T00:00:00Z",
    )


def _snap(providers=None, incidents=None) -> Snapshot:
    return Snapshot(
        providers=providers or [],
        incidents=incidents or [],
        checked_at="2025-01-01T00:00:00Z",
    )


class MaterialChangeTestCase(unittest.TestCase):
    def test_first_snapshot_is_material(self):
        self.assertTrue(has_material_change(None, _snap(providers=[_provider()])))

    def test_no_change_returns_false(self):
        s1 = _snap(providers=[_provider()])
        s2 = _snap(providers=[_provider()])
        self.assertFalse(has_material_change(s1, s2))

    def test_status_change_is_material(self):
        s1 = _snap(providers=[_provider(status="operational")])
        s2 = _snap(
            providers=[_provider(status="major_outage", is_available=False)]
        )
        self.assertTrue(has_material_change(s1, s2))

    def test_recovery_is_material(self):
        s1 = _snap(
            providers=[
                _provider(
                    status="major_outage", is_available=False, degraded=["API"]
                )
            ]
        )
        s2 = _snap(
            providers=[
                _provider(status="operational", is_available=True, degraded=[])
            ]
        )
        self.assertTrue(has_material_change(s1, s2))

    def test_availability_flip_is_material(self):
        s1 = _snap(providers=[_provider(is_available=True)])
        s2 = _snap(providers=[_provider(is_available=False)])
        self.assertTrue(has_material_change(s1, s2))

    def test_degraded_components_change_is_material(self):
        s1 = _snap(providers=[_provider(degraded=[])])
        s2 = _snap(providers=[_provider(degraded=["API"])])
        self.assertTrue(has_material_change(s1, s2))

    def test_degraded_components_order_is_not_material(self):
        s1 = _snap(providers=[_provider(degraded=["API", "Dashboard"])])
        s2 = _snap(providers=[_provider(degraded=["Dashboard", "API"])])
        self.assertFalse(has_material_change(s1, s2))

    def test_new_incident_is_material(self):
        s1 = _snap(providers=[_provider()], incidents=[])
        s2 = _snap(
            providers=[
                _provider(
                    incidents=1, title="Something broke", is_available=False
                )
            ],
            incidents=[_incident()],
        )
        self.assertTrue(has_material_change(s1, s2))

    def test_incident_resolution_is_material(self):
        s1 = _snap(
            providers=[
                _provider(
                    incidents=1, title="Something broke", is_available=False
                )
            ],
            incidents=[_incident(status="monitoring")],
        )
        resolved = IncidentRecord(
            id="i1",
            provider="a",
            title="Something broke",
            status="resolved",
            impact="major",
            affected_components=["API"],
            started_at="2025-01-01T00:00:00Z",
            resolved_at="2025-01-01T02:00:00Z",
            updated_at="2025-01-01T02:00:00Z",
        )
        s2 = _snap(
            providers=[_provider(incidents=0, title=None, is_available=True)],
            incidents=[resolved],
        )
        self.assertTrue(has_material_change(s1, s2))

    def test_incident_title_change_is_material(self):
        s1 = _snap(
            providers=[
                _provider(incidents=1, title="Old title", is_available=False)
            ],
            incidents=[_incident()],
        )
        new_inc = IncidentRecord(
            id="i1",
            provider="a",
            title="New title",
            status="investigating",
            impact="major",
            affected_components=["API"],
            started_at="2025-01-01T00:00:00Z",
            resolved_at=None,
            updated_at="2025-01-01T00:00:00Z",
        )
        s2 = _snap(
            providers=[
                _provider(incidents=1, title="New title", is_available=False)
            ],
            incidents=[new_inc],
        )
        self.assertTrue(has_material_change(s1, s2))

    def test_provider_set_change_is_material(self):
        s1 = _snap(providers=[_provider(slug="a")])
        s2 = _snap(providers=[_provider(slug="a"), _provider(slug="b")])
        self.assertTrue(has_material_change(s1, s2))

    def test_provider_order_does_not_matter(self):
        s1 = _snap(providers=[_provider(slug="a"), _provider(slug="b")])
        s2 = _snap(providers=[_provider(slug="b"), _provider(slug="a")])
        self.assertFalse(has_material_change(s1, s2))


class LatencyThresholdTestCase(unittest.TestCase):
    """Tests for the latency-based commit trigger."""

    def test_small_latency_jitter_is_not_material(self):
        # 50.0 -> 60.0 : delta=10ms, threshold=max(100, 10)=100 → no trigger
        s1 = _snap(providers=[_provider(latency=50.0)])
        s2 = _snap(providers=[_provider(latency=60.0)])
        self.assertFalse(has_material_change(s1, s2))

    def test_latency_jump_above_absolute_threshold_is_material(self):
        # 50.0 -> 250.0 : delta=200ms, threshold=max(100, 10)=100 → trigger
        s1 = _snap(providers=[_provider(latency=50.0)])
        s2 = _snap(providers=[_provider(latency=250.0)])
        self.assertTrue(has_material_change(s1, s2))

    def test_latency_change_below_relative_threshold_is_not_material(self):
        # 1000.0 -> 1100.0 : delta=100ms, threshold=max(100, 200)=200 → no trigger
        s1 = _snap(providers=[_provider(latency=1000.0)])
        s2 = _snap(providers=[_provider(latency=1100.0)])
        self.assertFalse(has_material_change(s1, s2))

    def test_latency_change_at_relative_threshold_is_material(self):
        # 1000.0 -> 1200.0 : delta=200ms, threshold=max(100, 200)=200 → trigger
        s1 = _snap(providers=[_provider(latency=1000.0)])
        s2 = _snap(providers=[_provider(latency=1200.0)])
        self.assertTrue(has_material_change(s1, s2))

    def test_latency_appearing_is_material(self):
        s1 = _snap(providers=[_provider(latency=None)])
        s2 = _snap(providers=[_provider(latency=50.0)])
        self.assertTrue(has_material_change(s1, s2))

    def test_latency_disappearing_is_material(self):
        s1 = _snap(providers=[_provider(latency=50.0)])
        s2 = _snap(providers=[_provider(latency=None)])
        self.assertTrue(has_material_change(s1, s2))

    def test_both_none_latency_is_not_material(self):
        s1 = _snap(providers=[_provider(latency=None)])
        s2 = _snap(providers=[_provider(latency=None)])
        self.assertFalse(has_material_change(s1, s2))

    def test_latency_trigger_disabled_when_thresholds_zero(self):
        s1 = _snap(providers=[_provider(latency=50.0)])
        s2 = _snap(providers=[_provider(latency=999.0)])
        self.assertFalse(
            has_material_change(
                s1, s2, latency_threshold_ms=0, latency_threshold_pct=0
            )
        )

    def test_custom_thresholds_are_respected(self):
        # delta=30ms, threshold=max(50, 5*0.1=0.5)=50 → no trigger
        s1 = _snap(providers=[_provider(latency=5.0)])
        s2 = _snap(providers=[_provider(latency=35.0)])
        self.assertFalse(
            has_material_change(
                s1, s2, latency_threshold_ms=50, latency_threshold_pct=0.1
            )
        )

        # Same change, lower threshold: max(20, 0.5)=20 → trigger
        self.assertTrue(
            has_material_change(
                s1, s2, latency_threshold_ms=20, latency_threshold_pct=0.1
            )
        )


if __name__ == "__main__":
    unittest.main()