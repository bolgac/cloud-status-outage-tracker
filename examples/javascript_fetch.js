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
