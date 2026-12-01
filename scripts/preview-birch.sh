#!/usr/bin/env bash
set -Eeuo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."
port="${BIRCH_PORT:-1314}"
export SITE_DESTINATION="${SITE_DESTINATION:-$PWD/.preview/silver-birch}"
export HUGO_RESOURCEDIR="${HUGO_RESOURCEDIR:-$PWD/.preview/resources}"
export HUGO_CACHEDIR="${HUGO_CACHEDIR:-$PWD/.preview/cache}"

./scripts/build.sh --theme silver-birch,2026 --baseURL "http://localhost:$port/" --noBuildLock

if [[ "${1:-}" != --build-only ]]; then
    exec "${PYTHON_BIN:-python3}" scripts/serve-preview.py "$port" "$SITE_DESTINATION"
fi
