# Silver Birch

Silver Birch and 2026 each import the blog base theme for shared templates, components and output formats. The production theme is selected in the root `config.yaml`.

## Preview and validate

Run the full preview from the repository root.

```sh
mise run preview-birch
```

Open http://localhost:1314/. The preview includes Pagefind and generated flight routes. It writes to `.preview/silver-birch/`. Use `BIRCH_PORT=1316` if the default port is busy. For live reload while editing templates and CSS, use `hugo server --theme silver-birch --port 1314`.

The site’s `/style-guide/` page shows the palette, typography, monogram, icons and article metadata. It also links to the downloadable artwork, adaptive SVG favicon and raster icons.

## Browser checks

```sh
npm ci --prefix tests/silver-birch
npm --prefix tests/silver-birch exec playwright -- install chromium
npm --prefix tests/silver-birch test -- --update-snapshots
npm --prefix tests/silver-birch test
```

Capture references before editing, then run the final command to compare changes. References live in `.preview/birch-snapshots/` and the HTML report is in `tests/silver-birch/playwright-report/`. Close any preview on port 1314, or set `BIRCH_TEST_URL=http://localhost:1314` to use it directly.

The suite covers the homepage, a metadata-bearing article, the Selborne walk and the style guide on desktop and mobile in daylight and dusk. The walk uses a local route fixture. Review live Mapbox tiles and controls on the Selborne walk and `/map/` in the full preview.

The **Silver Birch review** workflow checks canonical URLs and home feeds against 2026. It uploads a `silver-birch-review` artifact with the browser report and screenshots. Visual differences are advisory. The workflow compares with the PR base or the previous commit on pushes and captures current screenshots when a reference is unavailable.

## Theme resources

- `layouts/_partials/journal-resources.html` resolves the fingerprinted stylesheet bundle, birch artwork, adaptive favicon, Apple touch and Hypergraph PNGs, and page scripts. The head, topic filters and style guide share this partial.
- `assets/css/silver-birch.css` contains the journal palette, responsive frame and component styles. Hugo bundles it after the shared `blog-components.css`. At tablet widths above 600px through 850px, the artwork scales to the viewport height and sits in a responsive gutter.
- `assets/images/birch.webp` is the transparent botanical artwork. The inline monogram is in `layouts/_partials/journal-logo.html`, and the adaptive favicon is in `assets/images/silver-birch-icon.svg`.
- `data/silverBirch/` holds the shared SVG icon library, metadata mappings and map overlay colours used by templates and the style guide.
- The Apple touch (180 × 180) and Hypergraph (512 × 512) PNGs use the daylight monogram and palette from the adaptive SVG. Raster exports use a square ivory background so clients can apply their own masks.

## Content

Sticky posts supply the homepage’s selected journal entries. Optional numeric `featuredOrder` (lower first, default 1000) sets their editorial order; ties retain the existing date order. Three selections remain visible at every viewport width. The recent feed uses the existing list-item renderers, with topic filters and a link to the full stream.

Custom article metadata is an ordered list in front matter. Hugo supplies the date.

```yaml
metadata:
  - label: Location
    value: Glen Affric
```

Set `showMetadata: false` to hide article metadata.
