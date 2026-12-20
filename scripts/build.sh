#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
HUGO_BIN="${HUGO_BIN:-hugo}"
PAGEFIND_BIN="${PAGEFIND_BIN:-pagefind}"
PYTHON_BIN="${PYTHON_BIN:-python3}"
JQ_BIN="${JQ_BIN:-jq}"

require_command() {
    if ! command -v "$1" >/dev/null 2>&1; then
        printf 'Required command not found: %s\n' "$1" >&2
        printf 'Install the project tools with: mise install\n' >&2
        exit 1
    fi
}

require_command "$HUGO_BIN"
require_command "$PAGEFIND_BIN"
require_command "$PYTHON_BIN"
require_command "$JQ_BIN"

cd "$ROOT_DIR"

destination="${SITE_DESTINATION:-public}"

"$HUGO_BIN" \
    --gc \
    --minify \
    --cleanDestinationDir \
    --printPathWarnings \
    "$@" \
    --destination "$destination"

"$PYTHON_BIN" scripts/publication_state.py "$destination"

mkdir -p "$destination/.well-known"
cp "$destination/about/index.md" "$destination/.well-known/about.md"
mv "$destination/following.opml" "$destination/.well-known/following.opml"

# Keep the old discovery URL in sync with the bundled MCP app metadata.
"$PYTHON_BIN" scripts/generate_mcp_card.py mcp/main.ts "$destination/.well-known/mcp/server-card.json"

# Hugo generates an HTML redirect for the alias. Publish the same Markdown at the old URL for direct readers.
cp "$destination/shows/strictly-come-dancing-live-tour/index.md" \
    "$destination/blog/2009/strictly-come-dancing-live-tour/index.md"

"$PYTHON_BIN" scripts/generate_flights.py "$destination/flights.json"

"$PAGEFIND_BIN" --site "$destination"

"$JQ_BIN" -e . "$destination/feed.json" >/dev/null
"$JQ_BIN" -e . "$destination/activitypub/index.json" >/dev/null
"$JQ_BIN" -e . "$destination/map/index.json" >/dev/null
"$JQ_BIN" -e . "$destination/flights.json" >/dev/null
"$PYTHON_BIN" -c 'import sys, xml.dom.minidom; xml.dom.minidom.parse(sys.argv[1])' "$destination/.well-known/following.opml"

printf 'Build and output validation completed successfully.\n'
