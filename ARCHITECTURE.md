# Site architecture

## Ownership

- `content/`, `data/`, `archetypes/`: canonical content, structured data and authoring defaults.
- `layouts/`: site-owned RSS, JSON Feed, ActivityStreams, GeoJSON, OPML, Markdown representations, LLM discovery, MCP search and content classification helpers. These are interfaces to the content, not features of a particular visual theme. The shared Markdown link hook also lives here to preserve link resolution.
- `themes/silver-birch/`: self-contained visual presentation, HTML layouts and shortcodes, typography, artwork, navigation, gallery and map UI. Theme-specific style-guide outputs remain here. No imports from the legacy base theme.
- `themes/2026/` and `themes/base/`: legacy presentation only, retained until Silver Birch is released; 2026 still imports base. Both visual themes consume the site-owned output templates.
- `scripts/`, `tests/`, `.github/workflows/`: build, publishing and compatibility validation.

## Maintenance rules

Change content interfaces once at the site level. Keep semantic data helpers there if they serve both visual and nonvisual output. Keep HTML layouts, component styling and UI assets in the selected theme. Avoid root HTML presentation overrides except deliberately shared content-rendering hooks; Hugo gives root layouts precedence over theme layouts. Do not introduce theme-to-theme imports for Silver Birch. Site-specific static resources remain under the root static directory.

## Migration and release

The passing baseline is b8ed9c7 (GitHub Actions run 48955172815). The separation is intended to preserve existing behaviour; the moved files use their original Git blobs. Production remains on 2026 until release. Run the existing production-equivalent URL/feed comparison and browser regression suite before accepting changes. The legacy base and 2026 directories can be retired after release and preservation of a historical revision, not as part of this refactor.

## Reading journal

`data/reading/catalogue.json` identifies works and `data/reading/events.json` records reading history. The site-owned `reading/events.html` partial resolves those records and their original microblog posts. Silver Birch owns the HTML and styles. The annual Markdown and other source records still supply the existing non-HTML interfaces. See the [reconciliation report](docs/reading-reconciliation.md) for provenance and unresolved claims. See [Adding books to the reading journal](docs/authoring-books.md) for the authoring workflow.

## Journal discovery

`/stream/` uses the same entry renderer and topic filter as the homepage. Its All view includes the full journal. The topic views show up to 30 recent matches each. Annual blog archives use the same entry renderer with month headings and retain the existing 12-entry pagination. Month headings are in-page anchors on the archive page that contains those entries. The archive landing page still groups the existing blog entries by year and ranks tags by count.

`data/tag_metadata.yaml` keys are existing Hugo tag identifiers. Use `name` for the public label and optionally `description` for the tag page introduction and HTML metadata. Silver Birch uses Hugo's term title as the fallback and links to the original term page. Keep tag identifiers in content, feeds, Markdown and search data stable when refining a display label.
