---
title: Style Guide
date: 2026-01-28
description: A reference for the colors, typography, and design tokens used in this blog.
url: /style-guide/
layout: style-guide
---

<style>
.swatch-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
  gap: var(--space-md);
  margin: var(--space-md);
}

.swatch {
  display: flex;
  font-family: var(--font-sans);
  font-size: var(--text-xs);
}

.swatch-color {
  height: var(--space-2xl);
  width: var(--space-2xl);
  align-items: center;
  justify-content: center;
  color: white;
  font-weight: 600;
  text-shadow: 0 1px 3px rgba(0,0,0,0.3);
}
.swatch .x1 {
  width: var(--space-xl);
}

.swatch-info {
  background: var(--bg-surface);
  padding-left: var(--space-sm);
  min-height: 84px;
}

.swatch-name {
  font-weight: 600;
  color: var(--text-primary);
}

.typography-sample {
  padding: var(--space-lg);
  background: var(--bg-surface);
  border-radius: var(--border-radius);
  margin: var(--space-md) 0;
}

.typography-sample h1 { font-size: 2rem; margin-bottom: var(--space-sm); }
.typography-sample h2 { font-size: 1.5rem; margin-bottom: var(--space-sm); }
.typography-sample h3 { font-size: 1.25rem; margin-bottom: var(--space-sm); }
.typography-sample p { margin-bottom: var(--space-sm); }
.typography-sample code {
  background: var(--bg-code);
  padding: 2px 6px;
  border-radius: var(--border-radius-sm);
  font-family: var(--font-mono);
  font-size: 0.9em;
}

.spacing-scale {
  margin: var(--space-lg) 0;
}

.spacing-block {
  background: var(--colour-primary);
  margin-bottom: var(--space-sm);
  border-radius: 2px;
}
</style>

# Blog Style Guide

A reference for the colors, typography, and design tokens used in this blog.

## Colour Palette

### Primary Colours

<div class="swatch-grid">
  <div class="swatch">
    <div class="swatch-color x1" style="background: #006646;"></div>
    <div class="swatch-color x1" style="background: #009966;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Primary</div>
      <div class="swatch-hex">#006646 / #009966<br/> colour-primary</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: var(--colour-primary-bright);"></div>
    <div class="swatch-info">
      <div class="swatch-name">Primary Bright</div>
      <div class="swatch-hex">#00bb88<br/> colour-primary-bright</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: var(--colour-secondary);"></div>
    <div class="swatch-info">
      <div class="swatch-name">Secondary</div>
      <div class="swatch-hex">#dd8800<br/> colour-secondary</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: var(--colour-secondary-bright);"></div>
    <div class="swatch-info">
      <div class="swatch-name">Secondary Bright</div>
      <div class="swatch-hex">#eebb99<br /> colour-secondary-bright</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #006699;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Link Default</div>
      <div class="swatch-hex">#006699<br /> colour-link</div>
    </div>
  </div>

</div>

### Neutrals

<div class="swatch-grid">
  <div class="swatch">
    <div class="swatch-color x1" style="background: #333333; color: white;"></div>
    <div class="swatch-color x1" style="background: #e0e0e0; color: #333;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Text Primary</div>
      <div class="swatch-hex">Main text</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color x1" style="background: #666666; color: white;"></div>
    <div class="swatch-color x1" style="background: #b0b0b0; color: #333;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Text Secondary</div>
      <div class="swatch-hex">Meta info</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #999999; color: white;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Text Muted</div>
      <div class="swatch-hex">Placeholders</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color x1" style="background: #fafefd; border: 1px solid #ddd;"></div>
    <div class="swatch-color x1" style="background: #1a1d1a; border: 1px solid white;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Background</div>
      <div class="swatch-hex">Page bg</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color x1" style="background: #ffffff; border: 1px solid #ddd;"></div>
    <div class="swatch-color x1" style="background: #222522; border: 1px solid white;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Surface</div>
      <div class="swatch-hex">Cards, containers</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color x1" style="background: #f5f5f5; color: #333; border: 1px solid #ddd;"></div>
    <div class="swatch-color x1" style="background: #2a2d2a; color: white;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Code Background</div>
      <div class="swatch-hex">Code blocks</div>
    </div>
  </div>
</div>

### Additional

<div class="swatch-grid">
  <div class="swatch">
    <div class="swatch-color" style="background: #8FA998;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Sage Green</div>
      <div class="swatch-hex">#8FA998<br /> colour-sage</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #7FC5B4;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Seafoam</div>
      <div class="swatch-hex">#7FC5B4<br/>colour-seafoam</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #2D5A45;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Forest</div>
      <div class="swatch-hex">#2D5A45</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #5A7D8C;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Slate</div>
      <div class="swatch-hex">#5A7D8C<br />colour-slate</div>
    </div>
  </div>  
  <div class="swatch">
    <div class="swatch-color" style="background: #7AB8D9;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Sky</div>
      <div class="swatch-hex">#7AB8D9</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #006699;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Link Default</div>
      <div class="swatch-hex">#006699<br /> colour-link</div>
    </div>
  </div>  
  <div class="swatch">
    <div class="swatch-color" style="background: #D4C5E8;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Soft Lilac</div>
      <div class="swatch-hex">#D4C5E8</div>
    </div>
  </div>    
  <div class="swatch">
    <div class="swatch-color" style="background: #9B7BB8;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Lavender</div>
      <div class="swatch-hex">#9B7BB8</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #5A3A6E;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Deep Plum</div>
      <div class="swatch-hex">#5A3A6E</div>
    </div>
  </div>

<div class="swatch">
    <div class="swatch-color" style="background: #E6A833;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Golden Yellow</div>
      <div class="swatch-hex">#E6A833</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #E07B5B;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Coral</div>
      <div class="swatch-hex">#E07B5B</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #D96040;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Visited Places</div>
      <div class="swatch-hex">#D96040</div>
    </div>
  </div>  
  <div class="swatch">
    <div class="swatch-color" style="background: #8A8A8A; color: white;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Stone</div>
      <div class="swatch-hex">#8A8A8A</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #9E9A95; color: white;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Warm Gray</div>
      <div class="swatch-hex">#9E9A95</div>
    </div>
  </div>
  <div class="swatch">
    <div class="swatch-color" style="background: #2A2A2A; color: white;"></div>
    <div class="swatch-info">
      <div class="swatch-name">Charcoal</div>
      <div class="swatch-hex">#2A2A2A</div>
    </div>
  </div>  
</div>

---

## Typography

<div class="typography-sample">
  <h1 style="font-family: var(--font-heading);">Heading 1 — The Quick Brown Fox</h1>
  <h2 style="font-family: var(--font-heading);">Heading 2 — Pack my box with five dozen liquor jugs</h2>
  <h3 style="font-family: var(--font-heading);">Heading 3 — How vexingly quick daft zebras jump</h3>
  <p style="font-family: var(--font-body);">Headings use Bahnschrift, 'DIN Alternate', 'Franklin Gothic Medium', 'Nimbus Sans Narrow', sans-serif-condensed, sans-serif;</p>
  <p style="font-family: var(--font-body);">Body text — The quick brown fox jumps over the lazy dog. This is sample body text using transitional styles. The specific stack is Charter, 'Bitstream Charter', 'Sitka Text', Cambria, serif;</p>
  <p style="font-family: var(--font-body); font-size: var(--text-sm);">Small text — Metadata, captions, and timestamps use smaller text at 0.875rem.</p>
  <p><code>Inline code</code> uses monospace with a light gray background.</p>
  <pre>
Code samples use ui-monospace, 'Cascadia Code',
'Source Code Pro', Menlo, Consolas, 'DejaVu Sans Mono',
monospace
</pre>
</div>

## Spacing Scale

<div class="spacing-scale">
  <div class="spacing-block" style="width: 4px; height: var(--space-xs);"></div>
  <code>--space-xs</code> (4px)
  <div class="spacing-block" style="width: 8px; height: var(--space-sm);"></div>
  <code>--space-sm</code> (8px)
  <div class="spacing-block" style="width: 16px; height: var(--space-md);"></div>
  <code>--space-md</code> (16px)
  <div class="spacing-block" style="width: 24px; height: var(--space-lg);"></div>
  <code>--space-lg</code> (24px)
  <div class="spacing-block" style="width: 32px; height: var(--space-xl);"></div>
  <code>--space-xl</code> (32px)
  <div class="spacing-block" style="width: 48px; height: var(--space-2xl);"></div>
  <code>--space-2xl</code> (48px)
</div>

---

## Border Radius

| Variable | Pixels | Usage |
|----------|--------|-------|
| `--border-radius-sm` | 4px | Buttons, small elements |
| `--border-radius` | 8px | Cards, containers |

<div style="display: flex; gap: 20px; margin: 20px 0;">
  <div style="width: 40px; height: 40px; background: #009988; border-radius: 4px;"></div>
  <div style="width: 40px; height: 40px; background: #009988; border-radius: 8px;"></div>
</div>

---

## Shadows

| Variable | CSS | Usage |
|----------|-----|-------|
| `--shadow-sm` | `0 1px 3px rgba(0,0,0,0.08)` | Subtle depth |

<div style="display: flex; gap: 40px; margin: 20px 0;">
  <div style="width: 80px; height: 80px; background: white; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.08);"></div>
</div>
