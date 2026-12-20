"""Cloud Status Outage Tracker — zero-dependency cloud health dataset builder."""

from __future__ import annotations

__version__ = "1.0.0"

from .models import (
    CANONICAL_STATUSES,
    IncidentRecord,
    ProviderStatus,
    normalize_indicator,
    normalize_status,
    utc_now_iso,
)
from .sources import PROVIDER_SOURCES, ProviderSource, get_source
from .collector import check_all, check_provider

__all__ = [
    "__version__",
    "CANONICAL_STATUSES",
    "IncidentRecord",
    "ProviderStatus",
    "normalize_indicator",
    "normalize_status",
    "utc_now_iso",
    "PROVIDER_SOURCES",
    "ProviderSource",
    "get_source",
    "check_all",
    "check_provider",
]