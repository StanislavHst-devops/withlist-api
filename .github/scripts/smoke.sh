#!/usr/bin/env bash
set -euo pipefail

url="${1%/}"
sha="$2"

# Render deploy hooks return before the new container is ready.
for attempt in {1..36}; do
  version="$(curl --fail --silent --show-error --max-time 15 "$url/version" 2>/dev/null || true)"
  if jq -e --arg sha "$sha" '.sha == $sha' <<< "$version" >/dev/null 2>&1; then
    break
  fi
  if (( attempt == 36 )); then
    echo "The requested image SHA did not become active" >&2
    exit 1
  fi
  sleep 10
done

curl --fail --silent --show-error --max-time 20 "$url/health" | jq -e '.status == "healthy"' >/dev/null
curl --fail --silent --show-error --max-time 20 "$url/wishlists" | jq -e 'type == "array"' >/dev/null
echo "Smoke passed for $sha"
