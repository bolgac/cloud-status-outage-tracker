curl -sS https://raw.githubusercontent.com/bolgac/cloud-status-outage-tracker/main/data/status.json \
  | jq -r '
      .providers[]
      | select(.status != "operational" or (.is_available | not))
      | [.provider, .status, (.is_available | tostring), (.latency_ms | tostring), .active_incident_title // ""]
      | @tsv
    ' \
  | column -t -s $'\t'
