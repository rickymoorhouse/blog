# Silver Birch (development)

This is an opt-in overlay of the 2026 theme, not a replacement of its specialised templates. Preview using both themes in precedence order:

    hugo server --theme silver-birch,2026

Keep config.yaml unchanged until validation is complete. Existing sticky posts supply the featured section; existing list-item renderers supply the mixed-format feed.

Custom article fields are an ordered list:

    metadata:
      - label: Location
        value: Glen Affric

Set showMetadata: false to omit the bar. Date is sourced from Hugo. 

Before merging: install the approved transparent birch WebP at themes/silver-birch/assets/images/birch.webp (and publish it via Hugo Pipes); run the existing build and validation, compare URLs/feeds and review responsive pages, maps and dark mode. This initial overlay has not been build-tested.
