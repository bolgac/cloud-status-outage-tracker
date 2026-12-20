<h1 align="center">Cloud Provider Status &amp; Outage Tracker</h1>

<p align="center">
  <strong>Open, normalized snapshots of live status, component health, active incidents, and check latency from 5 major cloud infrastructure &amp; developer platform providers.</strong><br/>
  Hourly JSON / CSV datasets for <strong>Cloudflare, GitHub, Vercel, Supabase, and Hetzner</strong> — refreshed hourly (configurable), plus a <em>zero-dependency</em> Python library &amp; CLI you can run yourself.
</p>

<p align="center">
  <a href="https://github.com/bolgac/cloud-status-outage-tracker/commits/main">
    <img alt="Last Commit" src="https://img.shields.io/github/last-commit/bolgac/cloud-status-outage-tracker?style=for-the-badge&logo=git">
  </a>
  <img alt="Automated Sync" src="https://img.shields.io/badge/sync-hourly%20automated-brightgreen?style=for-the-badge&logo=githubactions">
  <img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white">
  <img alt="5 Cloud Providers" src="https://img.shields.io/badge/cloud%20providers-5-blue?style=for-the-badge">
  <a href="./LICENSE">
    <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue?style=for-the-badge">
  </a>
</p>

<p align="center">
  <a href="#-why-this-project-exists">Why This Exists</a> ·
  <a href="#-provider-coverage">Provider Coverage</a> ·
  <a href="#-datasets">Datasets</a> ·
  <a href="#-schema">Schema</a> ·
  <a href="#-quickstart">Quickstart</a> ·
  <a href="#-standalone-cli">Standalone CLI</a> ·
  <a href="#-support--donations">Donate</a> ·
  <a href="#-contributing">Contributing</a>
</p>

---

## ✨ Why This Project Exists

Every cloud provider exposes its status in a different shape: Cloudflare, GitHub, Vercel, and Supabase use Statuspage v2, while Hetzner only exposes a raw status page. Incident severities, component hierarchies, and availability indicators are not normalized between them — and each status page has a different idea of what "operational" means.

This repository publishes an automated, diff-tracked status archive that is:

- **Consistent**: every provider is normalized into a single canonical shape with `status`, `is_available`, `latency_ms`, `incident_count`, `active_incident_title`, and `degraded_components`.
- **Isolated**: every provider is checked inside its own try/except handler with an explicit timeout. One provider timing out, returning invalid JSON/XML, or blocking a probe never aborts the rest of the run — the failing provider is reported with `status: "unknown"` and the pipeline continues.
- **Broad yet focused**: covers **Cloudflare, GitHub, Vercel, Supabase, and Hetzner** across status, component health, active incidents, and check latency.
- **Deterministic**: UTC ISO-8601 timestamps ending in `Z`, latency rounded to 2 decimals, and updates that only commit **real changes** — no empty or noisy commits.
- **Self-contained**: includes a standalone CLI fetcher built on the Python standard library with **zero runtime dependencies**.

---

## 🔄 Provider Coverage

The published datasets are maintained by an automated pipeline that checks **every provider independently** with per-provider error isolation, explicit timeouts, and a custom `User-Agent`.

- **Per-provider isolation, not fallback** — every provider record is produced side-by-side. If one fails, it is logged with `status: "unknown"` and the run continues with the rest.
- **Status, incidents, and latency are collected together** — each check hits a single endpoint per provider (the Statuspage API for most providers, or a direct HTTP probe for Hetzner). `status` and `incidents` come from the parsed response, while `latency_ms` measures the HTTP round-trip time of that same check.
- **No API keys required** — every source is a public status endpoint (Statuspage API or status page URL). Nothing requires credentials, tokens, or paid access.
- **Diff-tracked publishing** — snapshots are only written and committed when a material change occurs: a status flip, an availability flip, a new or resolved incident, an incident title/status change, a change to the degraded component list, or a latency change exceeding **both** 100 ms and 20% of the previous reading. Small latency jitter does **not** trigger a commit.

**Cadence:** hourly by default (`SCHEDULER_INTERVAL_MINUTES=60`), configurable via the companion server worker.

### Per-Provider Sources

| Provider | Slug | Source Type | Endpoint |
| :--- | :--- | :--- | :--- |
| **Cloudflare** | `cloudflare` | Statuspage v2 | `www.cloudflarestatus.com/api/v2/summary.json` |
| **GitHub** | `github` | Statuspage v2 | `www.githubstatus.com/api/v2/summary.json` |
| **Vercel** | `vercel` | Statuspage v2 | `www.vercel-status.com/api/v2/summary.json` |
| **Supabase** | `supabase` | Statuspage v2 | `status.supabase.com/api/v2/summary.json` |
| **Hetzner** | `hetzner` | HTTP probe | `status.hetzner.com/` |

### Canonical Status Values

Every provider is normalized into one of the following values, regardless of the upstream indicator:

| Status | Meaning |
| :--- | :--- |
| `operational` | All systems normal |
| `degraded_performance` | Minor / elevated error rate |
| `partial_outage` | Major impact on some services |
| `major_outage` | Critical / full outage |
| `maintenance` | Planned maintenance window |
| `unknown` | Status could not be fetched or parsed |

### Source Type Semantics

The meaning of `is_available` and `latency_ms` depends on the source type. Both are set consistently per provider, based on the source it belongs to:

| Source Type | `latency_ms` | `is_available` |
| :--- | :--- | :--- |
| **Statuspage v2** | HTTP round-trip time of the Statuspage API call | `true` when `status == "operational"` **and** there are no active incidents |
| **HTTP probe** | HTTP round-trip time of the probe URL | `true` when the probe URL responds with a 2xx or 3xx status code |

Both `is_available` semantics mean "no issue detected". A provider with `status: "operational"` but an active incident is reported as `is_available: false`, so clients that only care about the boolean still get the right answer.

---

## 📦 Datasets

### Direct Endpoints

| File | Format | Raw URL | Best For |
| :--- | :--- | :--- | :--- |
| `data/status.json` | Pretty JSON | [`raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json`](https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json) | Humans, inspection, diffing |
| `data/status.min.json` | Minified JSON | [`…/data/status.min.json`](https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.min.json) | Fast downloads, lightweight clients |
| `data/status.csv` | CSV | [`…/data/status.csv`](https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.csv) | Spreadsheets, pandas, SQL/BI import |
| `data/incidents.json` | Pretty JSON | [`…/data/incidents.json`](https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/incidents.json) | Active &amp; recent incidents |
| `data/incidents.csv` | CSV | [`…/data/incidents.csv`](https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/incidents.csv) | Spreadsheets, pandas |
| `schema/status.schema.json` | JSON Schema (2020-12) | [`…/schema/status.schema.json`](https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/schema/status.schema.json) | Validation of `status.*` |
| `schema/incidents.schema.json` | JSON Schema (2020-12) | [`…/schema/incidents.schema.json`](https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/schema/incidents.schema.json) | Validation of `incidents.*` |

### Tracked Providers

Each provider is recorded **once per snapshot** in `status.*`, and can have **0 or more active incidents** in `incidents.*`.

| Provider | JSON `provider` | Data available |
| :--- | :--- | :--- |
| **Cloudflare** | `cloudflare` | status, availability, latency, incident count + title, degraded components |
| **GitHub** | `github` | same |
| **Vercel** | `vercel` | same |
| **Supabase** | `supabase` | same |
| **Hetzner** | `hetzner` | status, availability, latency |

---

## 📐 Schema

### `status.json` envelope

The example below shows the envelope plus **one** example provider record. The `providers` array always contains one record per tracked provider, and `count` reflects the total number of records.

```json
{
  "updated_at": "2026-12-05T20:00:00Z",
  "checked_at": "2026-12-05T20:00:00Z",
  "count": 5,
  "providers": [
    {
      "provider": "github",
      "name": "GitHub",
      "status": "operational",
      "is_available": true,
      "latency_ms": 123.45,
      "incident_count": 0,
      "active_incident_title": null,
      "degraded_components": [],
      "checked_at": "2026-12-05T20:00:00Z",
      "updated_at": "2026-12-05T20:00:00Z"
    }
  ]
}
```

Each provider record:

| Field | Type | Nullable | Description | Example |
| :--- | :--- | :--- | :--- | :--- |
| `provider` | string (slug) | no | Stable provider slug | `"cloudflare"` |
| `name` | string | no | Human-readable name | `"Cloudflare"` |
| `status` | enum | no | Canonical status (see table above) | `"operational"` |
| `is_available` | boolean | no | Availability indicator (source-type-specific; see above) | `true` |
| `latency_ms` | number \| null | yes | HTTP round-trip time of the check call in milliseconds (2 decimals) | `224.39` |
| `incident_count` | integer (≥ 0) | no | Count of active / unresolved incidents | `0` |
| `active_incident_title` | string \| null | yes | Title of the primary active incident | `"Elevated error rate"` |
| `degraded_components` | array of strings | no | Non-operational component names (pipe-separated in CSV) | `["API", "Dashboard"]` |
| `checked_at` | ISO-8601 UTC `Z` | no | When this record was collected | `"2026-12-05T20:00:00Z"` |
| `updated_at` | ISO-8601 UTC `Z` | no | When this record was last changed | `"2026-12-05T20:00:00Z"` |

### `incidents.json` envelope

The example below shows the envelope plus **one** example incident record. The `incidents` array contains all active and recent incidents across every tracked provider, and `count` reflects the total number of records.

```json
{
  "updated_at": "2026-12-05T20:00:00Z",
  "count": 1,
  "incidents": [
    {
      "id": "abc123",
      "provider": "github",
      "title": "Elevated latency",
      "status": "monitoring",
      "impact": "minor",
      "affected_components": ["API"],
      "started_at": "2026-12-05T19:42:00Z",
      "resolved_at": null,
      "updated_at": "2026-12-05T19:55:00Z"
    }
  ]
}
```

Each incident record:

| Field | Type | Nullable | Description | Example |
| :--- | :--- | :--- | :--- | :--- |
| `id` | string | no | Upstream incident identifier | `"abc123"` |
| `provider` | string (slug) | no | Owning provider slug | `"github"` |
| `title` | string | no | Incident title | `"Elevated latency"` |
| `status` | string | no | `investigating` \| `identified` \| `monitoring` \| `resolved` | `"monitoring"` |
| `impact` | string | no | `none` \| `minor` \| `major` \| `critical` | `"minor"` |
| `affected_components` | array of strings | no | Affected component names (pipe-separated in CSV) | `["API"]` |
| `started_at` | ISO-8601 UTC `Z` \| null | yes | Incident start | `"2026-12-05T19:42:00Z"` |
| `resolved_at` | ISO-8601 UTC `Z` \| null | yes | Resolution time, or `null` if active | `null` |
| `updated_at` | ISO-8601 UTC `Z` | no | Last upstream update | `"2026-12-05T19:55:00Z"` |

Notes:

- `null` in JSON is `""` (empty string) in CSV.
- `latency_ms` is rounded to 2 decimals; `null` when the check failed or the source does not provide a latency reading.
- `degraded_components` is a JSON array but a **pipe-separated string** in CSV (`API|Dashboard`).
- `is_available` is a real boolean in JSON and `true` / `false` in CSV.
- Providers are sorted by `provider` slug; incidents are sorted by `(provider, id)` — output is deterministic and diff-friendly.

### Example Status Record

```json
{
  "provider": "github",
  "name": "GitHub",
  "status": "degraded_performance",
  "is_available": false,
  "latency_ms": 187.42,
  "incident_count": 1,
  "active_incident_title": "Elevated latency",
  "degraded_components": ["API", "Actions"],
  "checked_at": "2026-12-05T20:00:00Z",
  "updated_at": "2026-12-05T20:00:00Z"
}
```

---

## 🚀 Quickstart

### Python (standard library only)

```python
import json
import urllib.request

URL = "https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json"

with urllib.request.urlopen(URL, timeout=30) as resp:
    payload = json.loads(resp.read().decode("utf-8"))

print(f"snapshot: {payload['checked_at']}  providers: {payload['count']}")

for p in payload["providers"]:
    lat = "n/a" if p["latency_ms"] is None else f"{p['latency_ms']}ms"
    flag = "OK" if p["status"] == "operational" and p["is_available"] else "ISSUE"
    print(
        f"{p['provider']:12s} | {p['status']:20s} | "
        f"avail={str(p['is_available']).lower():5s} | "
        f"lat={lat:>9s} | incidents={p['incident_count']} | {flag}"
    )
```

### JavaScript / Node.js 18+ (`fetch`)

```javascript
const URL = "https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json";
const res = await fetch(URL);
const data = await res.json();

console.table(
  data.providers.map(({ provider, status, is_available, latency_ms, incident_count }) => ({
    provider,
    status,
    available: is_available,
    latency_ms,
    incidents: incident_count,
  }))
);

const issues = data.providers.filter(
  (p) => p.status !== "operational" || !p.is_available
);
console.log("providers with issues:", issues.map((p) => p.provider));
```

### cURL + jq

Only providers with issues (non-operational or unreachable):

```bash
curl -sS https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json \
  | jq -r '
      .providers[]
      | select(.status != "operational" or (.is_available | not))
      | [.provider, .status, (.is_available | tostring), (.latency_ms | tostring), .active_incident_title // ""]
      | @tsv
    ' \
  | column -t -s $'\t'
```

Latency leaderboard (fastest → slowest, currently reachable):

```bash
curl -sS https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json \
  | jq -r '
      .providers
      | map(select(.latency_ms != null))
      | sort_by(.latency_ms)
      | .[]
      | [.provider, .latency_ms, .status]
      | @tsv
    ' \
  | column -t -s $'\t'
```

Full table of `status.json`:

```bash
curl -sS https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json \
  | jq -r '
      (.providers[0] | ["provider", "status", "is_available", "latency_ms", "incident_count", "active_incident_title"]),
      (.providers[]
       | [.provider, .status, (.is_available | tostring), (.latency_ms | tostring), (.incident_count | tostring), (.active_incident_title // "")])
      | @csv
    ' \
  | column -t -s ','
```

Active incidents across all providers:

```bash
curl -sS https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/incidents.json \
  | jq -r '
      .incidents[]
      | select(.status != "resolved")
      | [.provider, .status, .impact, .title, .started_at // ""]
      | @tsv
    ' \
  | column -t -s $'\t'
```

---

## 🛠️ Standalone CLI

This repository ships a **zero-dependency** CLI built on the Python standard library. No server, no database, no `.env`, no API keys — just run a snapshot yourself on your machine or in CI.

```bash
git clone https://github.com/bolgac/cloud-status-outage-tracker.git
cd cloud-status-outage-tracker
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -e .

# Check all 5 providers, write artifacts to data/
cloud-status-check --providers cloudflare,github,vercel,supabase,hetzner --timeout 15 --output-dir data

# Check just a couple of providers
cloud-status-check --providers cloudflare,github --timeout 10

# Print the status snapshot as JSON (files are still written)
cloud-status-check --providers cloudflare --json

# Inspect local snapshots
cloud-status --local --entity status
cloud-status --local --entity status --only-issues
cloud-status --local --entity status --provider github
cloud-status --local --entity incidents --only-issues

# Inspect the published remote snapshot (default URL)
cloud-status --entity status --only-issues

# Or override the remote base URL (any mirror hosting data/*.json)
cloud-status --url https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data --entity status --only-issues
```

Without installing (from a checkout):

```bash
# Windows PowerShell:
$env:PYTHONPATH = "src"
python -m cloud_status_tracker.check --providers cloudflare --timeout 15

# macOS / Linux:
PYTHONPATH=src python -m cloud_status_tracker.check --providers cloudflare --timeout 15
```

Each run produces:

- `data/status.json`, `data/status.min.json`, `data/status.csv`
- `data/incidents.json`, `data/incidents.csv`
- Validated against `schema/status.schema.json` and `schema/incidents.schema.json` before writing.

### Running Tests

```bash
python -m unittest discover -s tests -v
```

### Library usage (from Python)

```python
from pathlib import Path

from cloud_status_tracker.collector import check_all
from cloud_status_tracker.diff import Snapshot
from cloud_status_tracker.exporter import export_all
from cloud_status_tracker.models import utc_now_iso
from cloud_status_tracker.sources import PROVIDER_SOURCES

# Optionally filter providers before checking
wanted = {"cloudflare", "github"}
sources = [s for s in PROVIDER_SOURCES if s.slug in wanted]

providers, incidents = check_all(sources, timeout=15.0)
snapshot = Snapshot(
    providers=providers,
    incidents=incidents,
    checked_at=utc_now_iso(),
)

status_payload = snapshot.to_status_json()
for p in status_payload["providers"]:
    print(p["provider"], p["status"], p["latency_ms"])

# Or write the full dataset
export_all(snapshot, Path("data"))
```

---

## 💖 Support & Donations

This project is open-source under the MIT license and supported by community contributions. Donations help cover infrastructure, bandwidth, and maintenance.

- ⭐ **[GitHub Sponsors](https://github.com/sponsors/bolgac)** — recurring support
- ☕ **[Buy Me a Coffee](https://www.buymeacoffee.com/bolgac)**

### Crypto (multi-network)

| Network / Asset | Address |
| :--- | :--- |
| **BTC (Bitcoin)** | `3FiGD5moqSctBY93h11H3TvPncWLCe5up5` |
| **USDT / USDC — BEP20 (BSC)** | `0xac25c934e64a95ba38a5ca2c8ca149c8bf13eaa3` |
| **USDT / USDC — ERC20 (Ethereum)** | `0xac25c934e64a95ba38a5ca2c8ca149c8bf13eaa3` |
| **USDT — TRC20 (Tron)** | `T9zmkRHR49PKNgi2GvFReWzoX6mxvXwCwQ` |
| **SOL (Solana)** | `E5ap3b8C8hDi8rssmnoosMLer3nRefzaEJQYRW4LdkgE` |

> ⚠️ Always double-check the network before sending. Sending funds on an unsupported network can result in permanent loss.

Sponsors (with permission) may be listed in project updates or release notes.

---

## 🤝 Contributing

Found a data discrepancy, an endpoint change, or want to add a new cloud provider?

1. **[Open an Issue](https://github.com/bolgac/cloud-status-outage-tracker/issues/new)** including `provider`, `checked_at`, the observed vs. expected `status` / `latency_ms`, and — if relevant — the raw upstream response.
2. **Or [open a PR](https://github.com/bolgac/cloud-status-outage-tracker/pulls)** with clean, tested changes that pass schema validation and unit tests.
3. For **new providers** (add a `ProviderSource` in `sources.py`), **new source types**, or **schema changes**, please **[open an Issue](https://github.com/bolgac/cloud-status-outage-tracker/issues/new)** first so we can discuss normalization and reliability.

All contributors are expected to follow the **[Contributor Covenant](https://www.contributor-covenant.org/)**.

---

## 📄 License

**[MIT](LICENSE)** © [bolgac](https://github.com/bolgac).  
Published datasets and code in this repository are available under the MIT License.

---

<p align="center">
  <sub>Built by <strong>ByteArch</strong> · bolgac</sub>
</p>