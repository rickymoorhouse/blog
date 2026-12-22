#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

usage() {
    echo "Usage: scripts/deploy.sh [production|preview] [--build] [--dry-run]" >&2
    exit 2
}

# Existing publishers call deploy.sh with no arguments after stamping public/.
case "${1:-}" in
    production|preview) target=$1; shift ;;
    ""|--dry-run|--dryRun|--build) target=production ;;
    *) usage ;;
esac
build=false
dry_run=false
for option in "$@"; do
    case "$option" in
        --build) build=true ;;
        --dry-run|--dryRun) dry_run=true ;;
        *) usage ;;
    esac
done

case "$target" in
    production)
        url=https://rickymoorhouse.uk/
        destination=public
        bucket=rm-uk-blog
        keychain_service=bunny-s3
        zone_id=3422848
        ;;
    preview)
        url=https://blogpreview.b-cdn.net/
        destination=.preview/bunny
        bucket=rm-uk-preview
        keychain_service=bunny-s3-preview
        zone_id=6649439
        ;;
esac

if "$build"; then
    # Match the scheduler's clean checkout even when local notes lack draft flags.
    HUGO_IGNOREFILES='(^|/)blog/drafts/' SITE_DESTINATION="$destination" \
        ./scripts/build.sh --baseURL "$url"
fi

# Keep the legacy uploader's complete-build checks for both destinations.
python3 - "$destination" "$url" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, 'scripts')
from bunny_mirror import local_files

root = Path(sys.argv[1])
local_files(root)
if f'<link rel=canonical href={sys.argv[2]}>' not in (root / 'index.html').read_text():
    sys.exit(f"Expected a build for {sys.argv[2]} in {root}")
PY

if [[ -f ".env.$target" ]]; then
    source "./.env.$target"
fi
if [[ "${AWS_ACCESS_KEY_ID:-$bucket}" != "$bucket" ]]; then
    echo "Expected AWS_ACCESS_KEY_ID=$bucket for $target" >&2
    exit 1
fi
if [[ -z "${AWS_SECRET_ACCESS_KEY:-}" ]] && command -v security >/dev/null; then
    AWS_SECRET_ACCESS_KEY="$(security find-generic-password -s "$keychain_service" -w || true)"
fi
: "${AWS_SECRET_ACCESS_KEY:?Set AWS_SECRET_ACCESS_KEY for the selected storage zone}"
export AWS_ACCESS_KEY_ID="$bucket" AWS_SECRET_ACCESS_KEY AWS_EC2_METADATA_DISABLED=true

if ! "$dry_run"; then
    api_key="${BUNNY_API_KEY:-${BUNNYCDN_APIKEY:-}}"
    if [[ -z "$api_key" ]] && command -v security >/dev/null; then
        api_key="$(security find-generic-password -s bunny-apikey -w || true)"
    fi
    : "${api_key:?Set BUNNY_API_KEY or store bunny-apikey in Keychain}"
fi
unset BUNNY_API_KEY BUNNYCDN_APIKEY

# Hugo 0.163.3 can prefer deployment.target in config over --target.
export HUGO_DEPLOYMENT_TARGET="$target"
args=(--destination "$destination" --invalidateCDN=false)
if "$dry_run"; then
    exec hugo deploy "${args[@]}" --dryRun
fi
hugo deploy "${args[@]}"

echo "Purging $url (Pull Zone $zone_id)"
printf 'AccessKey: %s\n' "$api_key" |
    curl --fail --silent --show-error --header @- \
        --header 'Content-Type: application/json' --data '{}' \
        "https://api.bunny.net/pullzone/$zone_id/purgeCache"
