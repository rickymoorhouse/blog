# Silver Birch

Silver Birch is an opt-in Hugo theme layered over the 2026 theme. Hugo loads Silver Birch first and uses 2026 for shared templates, styles and output formats. The production theme is selected in the root `config.yaml`.

## Preview and validate

```sh
hugo server --theme silver-birch,2026
```

For a build with the search index, run the repository build and validation steps from the root with the theme override.

```sh
./scripts/build.sh --theme silver-birch,2026
python3 scripts/validate.py
```

The site’s `/style-guide/` page shows the palette, typography, monogram, icons and article metadata. It also links to the downloadable artwork, adaptive SVG favicon and raster icons.

## Theme resources

- `layouts/_partials/journal-resources.html` resolves and fingerprints the base and theme stylesheets, birch artwork, adaptive favicon, Apple touch and Hypergraph PNGs, and page scripts. The head, topic filters and style guide share this partial.
- `assets/css/silver-birch.css` contains the journal palette, responsive frame and component overrides. It loads after the 2026 stylesheet. At tablet widths above 600px through 850px, the artwork scales to the viewport height and sits in a responsive gutter.
- `assets/images/birch.webp` is the transparent botanical artwork. The inline monogram is in `layouts/_partials/journal-logo.html`, and the adaptive favicon is in `assets/images/silver-birch-icon.svg`.
- `data/silverBirch/` holds the shared SVG icon library, metadata mappings and map overlay colours used by templates and the style guide.
- The Apple touch (180 × 180) and Hypergraph (512 × 512) PNGs use the daylight monogram and palette from the adaptive SVG. Raster exports use a square ivory background so clients can apply their own masks.

## Content

Sticky posts supply the homepage’s featured cards. The recent feed uses the existing list-item renderers, with topic filters and a link to the full stream.

Custom article metadata is an ordered list in front matter. Hugo supplies the date.

```yaml
metadata:
  - label: Location
    value: Glen Affric
```

Set `showMetadata: false` to hide the metadata bar.
