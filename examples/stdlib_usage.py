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