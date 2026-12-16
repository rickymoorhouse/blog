# Silver Birch style guide

The [interactive guide]({{ .Permalink }}) shows the computed tokens in daylight and dusk, with copyable colour values and SVG icons.

- [Colours]({{ .Permalink }}#colours) covers the journal palette, syntax highlighting and inherited 2026 tokens.
- [Icons]({{ .Permalink }}#icons) lists the hand-drawn and outline icons and how article metadata selects them.
- [Maps]({{ .Permalink }}#maps) lists the daylight and dusk colours for walking routes, flights, visited places and marker outlines.
- [Examples]({{ .Permalink }}#examples) covers article metadata, typography, and code. Prose, headings and photographic titles use serif. Dates, metadata, interface labels and the masthead tagline use system sans-serif. Code and technical identifiers use monospace.

{{ $assets := partialCached "journal-resources.html" . -}}
[Download the adaptive SVG favicon]({{ $assets.favicon.Permalink }}) or the [transparent birch artwork]({{ $assets.birch.Permalink }}).
