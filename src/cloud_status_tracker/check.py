"""CLI ``cloud-status-check`` — one-shot provider status check & export."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .collector import check_all
from .diff import Snapshot
from .exporter import export_all
from .models import utc_now_iso
from .sources import PROVIDER_SOURCES, ProviderSource
from .validation import validate_incidents_payload, validate_status_payload


def _filter_sources(providers_arg: str | None) -> list[ProviderSource]:
    if not providers_arg:
        return list(PROVIDER_SOURCES)
    slugs = {s.strip() for s in providers_arg.split(",") if s.strip()}
    return [s for s in PROVIDER_SOURCES if s.slug in slugs]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cloud-status-check",
        description="Check cloud provider status endpoints and write normalized data files.",
    )
    parser.add_argument(
        "--providers",
        help="Comma-separated provider slugs to check (default: all known providers)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=10.0,
        help="Per-provider HTTP timeout in seconds (default: 10.0)",
    )
    parser.add_argument(
        "--output-dir",
        default="data",
        help="Directory to write normalized files into (default: data)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Also print the status JSON payload to stdout",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging on stderr",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )

    sources = _filter_sources(args.providers)
    if not sources:
        print("No matching providers found.", file=sys.stderr)
        return 2

    providers, incidents = check_all(sources, timeout=args.timeout)
    snapshot = Snapshot(
        providers=providers,
        incidents=incidents,
        checked_at=utc_now_iso(),
    )

    status_payload = snapshot.to_status_json()
    incidents_payload = snapshot.to_incidents_json()
    errors = (
        validate_status_payload(status_payload)
        + validate_incidents_payload(incidents_payload)
    )
    if errors:
        for err in errors:
            print(f"VALIDATION ERROR: {err}", file=sys.stderr)
        return 1

    export_all(snapshot, Path(args.output_dir))

    if args.json:
        print(json.dumps(status_payload, indent=2))

    return 0


if __name__ == "__main__":
    sys.exit(main())