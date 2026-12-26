#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if (( $# > 1 )) || [[ $# == 1 && $1 != --dry-run ]]; then
    echo "Usage: $0 [--dry-run]" >&2
    exit 2
fi

endpoint=https://api.bunny.net/compute/script/96568
deno check --frozen main.ts
payload=$(jq -Rs '{Code: .}' main.ts)
if [[ ${1:-} == --dry-run ]]; then
    echo "Would upload main.ts to $endpoint/code and publish it."
    exit 0
fi

api_key="${BUNNY_API_KEY:-${BUNNYCDN_APIKEY:-}}"
unset BUNNY_API_KEY BUNNYCDN_APIKEY
if [[ -z "$api_key" ]] && command -v security >/dev/null; then
    api_key=$(security find-generic-password -s bunny-apikey -w || true)
fi
: "${api_key:?Set BUNNY_API_KEY or store bunny-apikey in Keychain}"

post() {
    printf 'AccessKey: %s\n' "$api_key" |
        curl --fail-with-body --silent --show-error --header @- \
            --header 'Content-Type: application/json' --request POST "$@"
}

echo "Uploading main.ts to Bunny script 96568"
post "$endpoint/code" --data-binary "$payload"
echo "Publishing script 96568"
post "$endpoint/publish"
echo "Published https://mcp.rickymoorhouse.uk/mcp"
