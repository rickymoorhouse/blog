# Silver Birch: design brief and finalisation plan

Status: agreed direction, 12 December 2026. Baseline: feature/silver-birch-theme at 8a623a4. Woodland Green is the permanent design identity; production release remains subject to validation.

## Intent

A curated corner of the web, not a corporate blog template. A personal space on the independent web, shaped by curiosity rather than a publishing schedule. Work, life, photography, reading and experiences should feel deliberately collected, not automatically assembled.

Someone arriving for an API article should discover photography; someone arriving for a photograph should discover the journal. The site is primarily for its author, with visitors invited to explore.

## Goals and principles

- Visible authorship: warm welcome, authentic handwritten signature, original monogram, personal photography and seasonal botanical artwork.
- Confident green identity: use woodland green (#24543e); keep warm paper (#f8f6ef) and ink (#293229). Avoid spreading accents indiscriminately.
- Editorial rather than corporate: expressive serif type, clear hierarchy, quiet metadata, open compositions, fewer generic cards and pills.
- Curation alongside chronology: intentional featured selection and ordering; mixed interests, not publishing frequency, shape the front page.
- Shared visual language, distinct treatments for essays, reading, shows, photographs, travel, projects and links.
- Independent-web discovery: make the existing archive, reading history, blogroll, colophon and feeds easy to find.
- Mobile has equal personality; preserve readability, accessibility, performance and existing URLs/feeds.

## Baseline audit

Implemented: warm paper and dotted texture, moss palette (#526b47), monogram, botanical gutter, mobile seasonal twigs, light/dark/system appearance, sticky featured posts, topic filters, chronological stream, dedicated show and gallery layouts, compact external links, article rhythm, archive, blogroll, reading history, colophon, RSS/JSON Feed and regression suite.

Gaps: homepage hero has no visible introduction; signature.svg exists but is not used there. Transparent masthead and neutral headings weaken green identity. Featured cards use uniform 600x172 image crops; third selection is hidden at tablet widths. Footer is utility-oriented and omits blogroll/reading links. Verify desktop seasonal asset selection, reading cover treatment and older category styling in the browser.

## Plan

### Pass 1 — visual identity (SB-01, SB-02, SB-09, SB-19, SB-20)
Capture baseline; compare A: green masthead, B: green navigation, C: green typography and footer. Compare both original forest and proposed woodland green. Decision (12 December): woodland green and C (green typography and footer) preferred. The filled header/navigation treatments compete with the tree; keep the paper masthead. Align the site footer background with the responsive trunk contour, with no margin on mobile where the trunk is absent. A header behind the tree is a possible future experiment, not planned now. Verify homepage and article in daylight/dusk, desktop/mobile/tablet before release.

### Pass 2 — personal homepage (SB-03–05, SB-07)
Implemented on personality branch (12 December): author-supplied welcome, original signature as a green mask, open editorial featured entries with fitted photographs, optional featuredOrder and all three visible at every width. Browser review pending. Preserve mixed topics and recent stream.

### Pass 3 — editorial consistency (SB-08–14)
Review reading, shows, projects, photos, essays and external links; quiet metadata and labels; check heading rhythm, seasonal artwork and responsive balance. Update style guide and colophon.

### Pass 4 — exploration (SB-06, SB-15–18)
Initial personal footer implemented on personality branch, with links to existing blogroll, reading, archive, RSS, projects, photos and about. Browser review pending. Consider archive selection, independent seasonal photograph and /now page; these additions are not release blockers.

### Pass 5 — release validation (SB-21–23)
Run Hugo preview and existing Playwright suite; compare canonical URLs and feeds with 2026; review actual Safari/mobile, breakpoint widths 600/601 and 850/851, keyboard focus, contrast, search and all content types. Visual tests must include real fonts and live maps in addition to fixtures. No release or merge until review.

## Acceptance questions

- Would someone who knows the author recognise the site without the name?
- Does the homepage introduce a person, not a brand or job title?
- Can visitors discover different interests naturally, including from an article landing page?
- Does green feel intentional without overwhelming the artwork or reading experience?
- Is curated content available at every width?
- Are accessibility, independent-web outputs and existing functionality preserved?

## Non-goals

Do not restore the old vertical navigation, blue link palette or entire split-column layout. No engagement-driven calls to action, generic stock imagery or unnecessary decorative components. Do not rebuild shared Hugo infrastructure or change production theme selection for a prototype.

## Consolidation decisions

- Signature sits below the welcome paragraph, right-aligned, smaller and in lighter fern green (#397b55; lighter sage in dusk).
- Featured photographs use consistent 3:2 frames with centred cover crops, including tablet/mobile.
- Woodland footer headings explicitly use ivory (#f8f6ef) for readability.
- These refinements require browser verification.

## Homepage selections (SB-24)

Edit `params.silverBirch.featured` in [config.yaml](../../config.yaml). List up to three absolute Hugo content paths, without `content/` or `/index.md`, in the order the cards should appear. Use the bundle directory name even when the public URL uses a different slug. The build rejects unresolved paths, duplicates, drafts and pages outside the main sections. An empty list hides the section. If the setting is absent, Silver Birch uses the existing `sticky` and `featuredOrder` rules.

## Release palette

| Role | Daylight | Dusk |
| --- | --- | --- |
| Paper | `#F8F6EF` | `#202720` |
| Main ink | `#293229` | `#E9E5D8` |
| Links and editorial headings | `#24543E` | `#C0D4AE` |
| Footer with ivory text | `#24543E` | `#1B382B` |
| Secondary accent, decorative rules and photo tape | `#D09838` | `#D09838` |
| Ochre foreground for icons, itinerary markers, map points and show ratings | `#805819` | `#D4B579` |
| Archive count bars with black labels | `#D09838` | `#D4B579` |

## Editorial consistency pass — first implementation

Reading microblog entries now share detection logic with the Reading filter and receive a quiet book-icon label, with the original prose, links and ratings intact. Optional page-local cover resources are supported; no automatic remote cover fetching or guessed ISBN matches. Photos, flights and talks receive quiet contextual labels instead of category pills. Existing show/project layouts and content are retained. Article section headings use the chosen green; linked articles use the label “From elsewhere”. Colophon palette updated. Verify actual output, especially historical entries, in browser; seasonal desktop artwork remains the restored ink trunk, with seasonal twigs on mobile. Full seasonal ink trunk variants remain future artwork work.

## Article landing refinement

Reduce article title and section-heading scale, tighten title line height and balance wrapped titles. The desktop footer panel begins at the edge of the illustration gutter, with an inset for its links. The same gutter clips the fixed ink trunk at every scroll position. At 600px and below, the footer is full width and the masthead uses the four seasonal twigs.

## Architecture and branch consolidation

Woodland Green is permanent in the main Silver Birch stylesheet. Retire the experimental colour stylesheet and URL switches; retain light/dark/system appearance. Consolidate personality work into feature/silver-birch-theme (the existing CI branch). Keep the personality ref temporarily as a recovery pointer, not an active development branch. No production merge yet.

Next milestone: make Silver Birch own its presentation independently of the base theme. Move content interfaces (feeds, Markdown, search, LLM discovery) and genuinely shared site helpers to site-level layouts as appropriate. First migrate effective templates and assets without changing output; validate routes, feeds, structured data and visual behaviour before removing legacy inheritance. Preserve 2026 as a historical release when Silver Birch ships.

## Layer separation — implementation

Recovery baseline: b8ed9c7 (passing CI run 48955172815). Silver Birch now owns its effective HTML templates, stylesheets and UI assets, with no base module import. Stage 1 (2c683ea) copied inherited files by blob identity without replacing overrides. Stage 2 moves the shared content interfaces and data helpers to the repository-level layouts directory by blob identity, removing their redundant theme copies. The 2026 theme and its presentation-only base dependency remain available for production and parity testing until release. The root content interfaces serve both themes. Silver Birch's own style-guide Markdown remains with its theme. HTML shortcodes and UI-specific helpers remain presentation-owned; shared Markdown shortcodes and content classification/description helpers are site-owned. No content, output paths, or theme selection changes are intended. Validate each commit in CI before starting further design changes.

## Semantic foundations and visual review

Use one primary heading in page templates, H2 entry headings in historical lists, non-heading metadata, named pagination, labelled Connections, and a keyboard skip link. Preserve Contact's authored primary heading and bespoke layout. The semantic pass leaves visual refinements for the subsequent review; content interfaces remain site-owned and unchanged. Expanded CI captures include full-page Contact at desktop, mobile and tablet widths in both appearances, plus standalone, discovery, gallery, travel and journal pages. Validate the rendered output before accepting the semantic pass.

## Standalone page review refinements

About, Contact and Colophon reviewed positively in daylight and dusk. Use the shared birch width for the actual background and footer contour, with a 5% viewport-height overscan to avoid exposing the bottom of the artwork; preserve its natural aspect ratio. Daylight footer stays woodland green (#24543e); dusk uses a dedicated deeper woodland tone (#1b382b), retaining ivory text. Mobile twig treatment unchanged. Verify on tall desktop/tablet viewports.

## Photography review

Keep the Photos heading above the masonry columns. Use 2px corners and captions below the images, with quiet serif titles and muted dates and camera settings. Show a small gallery icon and photograph count beside the date for multi-image entries. Single-photo entries open directly in the original-image lightbox. Use bottom padding on masonry items to keep the vertical gutter from carrying into the next column in WebKit. Preserve photographic proportions, top alignment and compact gutters. Keep captions and gallery indicators below the images. Tape and decorative mounting corners are deferred.

Use serif for prose, headings and photographic titles. Use system sans-serif for dates, metadata (including EXIF), interface labels and the masthead tagline. Use tabular numerals for dates, counts and camera settings. Reserve monospace for code and technical identifiers.

### Travel and walking

Place the trip title above the map and itinerary. On desktop, give the map roughly two thirds of the available width. On mobile, place the itinerary below the map. Preserve the itinerary’s chronological order and destination links. Fit the map to the trip’s route and place data at the displayed size.

Use the ochre foreground for visited places, itinerary markers and walking endpoints. Keep route lines woodland green. Show the walk distance as a value and unit in the metadata and keep the map at article width.

### Photographs in articles

Give consecutive automatic photographs up to four places in a justified row. Keep captions below each photograph, retain the original proportions, and stack rows of three or four in reading order on mobile. Explicit sizing, alignment, pairs and full-width images interrupt automatic grouping. The `photorow` shortcode sets a row explicitly. Closing galleries omit photographs already embedded in the article.

## Journal and archive discovery

The journal introduction explains what readers can find and links directly to API Connect, reading, photography, travel, shows and archive search. Topic controls use the same labels and interactions as the homepage. Annual archives group stream entries beneath serif month headings.

The archive keeps search above separate year and tag lists. Shaded ochre bars show relative counts and carry the exact numbers. The lists collapse to one column on small phones in daylight and dusk.

### Article endings and Connections

Align the ending with the prose column and use the article's spacing step. A small decorative leaf sits between fine `#D09838` rules until the hand-drawn botanical SVG is ready. Icons use a deeper ochre in daylight and a lighter ochre at dusk. Tags use the taxonomy display names and appear as underlined links after a tag icon. The file icon groups Markdown view and copy controls. Copy keeps keyboard focus and announces the result.

Connections reuse the journal stream's content-specific entries in the editor's chosen order. A short note can explain a relationship. The model and reference validation live in the site's shared layouts. The section appears when the editor supplies entries. The [authoring guide](../../docs/authoring-connections.md) documents references, the optional heading, and examples.

Article navigation returns to the journal or the relevant collection. An authored onward link takes priority. A reading note can lead to the reading journal, and a show or gallery can lead to a chronological neighbour. The navigation omits destinations already offered as Connections.
