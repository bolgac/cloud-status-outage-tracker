"""CLI ``cloud-status`` — query the published dataset."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_URL = (
    "https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data"
)
USER_AGENT = (
    "cloud-status-cli/1.0.0 "
    "(+https://github.com/bolgac/cloud-status-outage-tracker)"
)


def _http_get_json(url: str, timeout: float) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _read_local_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _render_table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def fmt(cells: list[str]) -> str:
        return "  ".join(cell.ljust(widths[i]) for i, cell in enumerate(cells))

    lines = [fmt(headers), "  ".join("-" * w for w in widths)]
    for row in rows:
        lines.append(fmt(row))
    return "\n".join(lines)


def _print_status(
    payload: dict[str, Any], provider: str | None, only_issues: bool
) -> None:
    providers = payload.get("providers", [])
    if provider:
        providers = [p for p in providers if p.get("provider") == provider]
    if only_issues:
        providers = [p for p in providers if not p.get("is_available")]

    if not providers:
        print("No providers match the filter.")
        return

    headers = [
        "PROVIDER", "STATUS", "AVAILABLE", "INCIDENTS", "LATENCY_MS", "DEGRADED"
    ]
    rows = []
    for p in providers:
        latency = p.get("latency_ms")
        rows.append([
            str(p.get("provider", "")),
            str(p.get("status", "")),
            str(p.get("is_available", "")),
            str(p.get("incident_count", 0)),
            f"{latency:.2f}" if isinstance(latency, (int, float)) else "-",
            ",".join(p.get("degraded_components") or []) or "-",
        ])
    print(_render_table(headers, rows))


def _print_incidents(
    payload: dict[str, Any], provider: str | None, only_issues: bool
) -> None:
    incidents = payload.get("incidents", [])
    if provider:
        incidents = [i for i in incidents if i.get("provider") == provider]
    if only_issues:
        incidents = [i for i in incidents if i.get("status") != "resolved"]

    if not incidents:
        print("No incidents match the filter.")
        return

    headers = ["PROVIDER", "STATUS", "IMPACT", "ID", "TITLE"]
    rows = [
        [
            str(inc.get("provider", "")),
            str(inc.get("status", "")),
            str(inc.get("impact", "")),
            str(inc.get("id", "")),
            str(inc.get("title", "")),
        ]
        for inc in incidents
    ]
    print(_render_table(headers, rows))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cloud-status",
        description="Query the cloud-status-outage-tracker public dataset.",
    )
    parser.add_argument(
        "--local",
        action="store_true",
        help="Read from ./data instead of the remote URL",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_URL,
        help=f"Base URL for dataset files (default: {DEFAULT_URL})",
    )
    parser.add_argument(
        "--entity",
        choices=["status", "incidents"],
        default="status",
        help="Which dataset to query (default: status)",
    )
    parser.add_argument("--provider", help="Filter to a single provider slug")
    parser.add_argument(
        "--only-issues",
        action="store_true",
        help="Only show unavailable providers / active incidents",
    )
    parser.add_argument("--timeout", type=float, default=10.0)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    filename = f"{args.entity}.json"
    try:
        if args.local:
            payload = _read_local_json(Path("data") / filename)
        else:
            payload = _http_get_json(
                f"{args.url.rstrip('/')}/{filename}", args.timeout
            )
    except Exception as exc:  # noqa: BLE001
        print(f"Error loading dataset: {exc}", file=sys.stderr)
        return 1

    if args.entity == "status":
        _print_status(payload, args.provider, args.only_issues)
    else:
        _print_incidents(payload, args.provider, args.only_issues)
    return 0


if __name__ == "__main__":
    sys.exit(main())