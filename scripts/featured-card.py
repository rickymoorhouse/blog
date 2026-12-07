#!/usr/bin/env python3
"""Generate a featured image card for posts that don't include a photo.

For each post given, if its page bundle has no image of its own, this renders
a 1200x630 PNG card styled for the Silver Birch theme and saves it in the
bundle as featured-card.png, then sets `featured: featured-card.png` in the
front matter so the theme uses it for og:image, JSON-LD and featured cards.

A single-file post (content/blog/2026/foo.md) is turned into a page bundle
(content/blog/2026/foo/index.md) first, using `git mv` when the file is
tracked. Permalinks don't change: they come from the slug or title.

Usage:
    venv/bin/python scripts/featured-card.py content/blog/2026/11-18-eso.md
    venv/bin/python scripts/featured-card.py content/blog/2026 --dry-run
    venv/bin/python scripts/featured-card.py content/blog/2026/foo --force

Needs Pillow and PyYAML (see scripts/requirements.txt).
"""
import argparse
import functools
import re
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path
from xml.etree import ElementTree

import yaml
from PIL import Image, ImageDraw, ImageFont

CARD_NAME = "featured-card.png"
WIDTH, HEIGHT = 1200, 630
MARGIN = 80
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".tif", ".tiff", ".heic"}

REPO = Path(__file__).resolve().parent.parent
THEME = REPO / "themes" / "silver-birch"
CSS = THEME / "assets" / "css" / "silver-birch.css"
BIRCH = THEME / "assets" / "images" / "birch.webp"
LOGO = THEME / "layouts" / "_partials" / "journal-logo.html"
SITE_LABEL = "rickymoorhouse.uk"
LOGO_SIZE = 82

DEFAULT_COLOURS = {
    "bg-body": "#f8f6ef",
    "text-primary": "#293229",
    "text-muted": "#626e5c",
    "link-color": "#405c37",
    "journal-line": "#d3d4c8",
}

TITLE_FONTS = [
    ("Charter.ttc", 3), ("Charter Bold.ttf", 0), ("bchb.ttf", 0),
    ("Cambriab.ttf", 0), ("Times New Roman Bold.ttf", 0),
    ("LiberationSerif-Bold.ttf", 0), ("DejaVuSerif-Bold.ttf", 0),
]
MONO_FONTS = [
    ("Menlo.ttc", 0), ("Consolas.ttf", 0), ("DejaVuSansMono.ttf", 0),
    ("Courier New.ttf", 0), ("LiberationMono-Regular.ttf", 0),
]

FONT_DIRS = [
    Path.home() / "Library" / "Fonts",
    Path("/Library/Fonts"),
    Path("/System/Library/Fonts"),
    Path("/usr/share/fonts"),
]


# --- theme colours and fonts -------------------------------------------------

def theme_colours():
    """Read the daylight palette from the theme's CSS custom properties."""
    colours = dict(DEFAULT_COLOURS)
    if CSS.exists():
        css = CSS.read_text(encoding="utf-8")
        for name in colours:
            m = re.search(rf"--{name}:\s*(#[0-9a-fA-F]{{3,8}})\s*;", css)
            if m:
                colours[name] = m.group(1)
    return colours


@functools.lru_cache(maxsize=None)
def find_font(filename):
    for d in FONT_DIRS:
        for p in d.rglob(filename) if d.exists() else []:
            return str(p)
    return None


# --- logo ----------------------------------------------------------------------

def logo_paths():
    """[(path_data, opacity)] from the Silver Birch journal monogram."""
    if not LOGO.exists():
        return None
    svg = ElementTree.parse(LOGO).getroot()
    viewbox = [float(value) for value in svg.attrib["viewBox"].split()]
    paths = [
        (path.attrib["d"], float(path.get("opacity", 1)))
        for path in svg.findall("{*}path")
    ]
    return viewbox, paths


def path_polygons(d, steps=24):
    """Flatten SVG path data (M/L/H/V/C/Z, absolute or relative) to polygons."""
    tokens = re.findall(r"[MmLlHhVvCcZz]|-?(?:\d+\.?\d*|\.\d+)(?:e-?\d+)?", d)
    polys, poly = [], []
    x = y = sx = sy = 0.0
    cmd, i = None, 0
    while i < len(tokens):
        if tokens[i].isalpha():
            cmd = tokens[i]
            i += 1
            if cmd in "Zz":
                if poly:
                    polys.append(poly)
                poly, x, y = [], sx, sy
                continue
        rel = cmd.islower()
        c = cmd.upper()
        nums = lambda n: [float(t) for t in tokens[i:i + n]]
        if c in "ML":
            dx, dy = nums(2); i += 2
            x, y = (x + dx, y + dy) if rel else (dx, dy)
            if c == "M":
                if poly:
                    polys.append(poly)
                poly, sx, sy = [], x, y
                cmd = "l" if rel else "L"  # extra pairs after M are lines
            poly.append((x, y))
        elif c in "HV":
            (v,) = nums(1); i += 1
            if c == "H":
                x = x + v if rel else v
            else:
                y = y + v if rel else v
            poly.append((x, y))
        elif c == "C":
            x1, y1, x2, y2, ex, ey = nums(6); i += 6
            if rel:
                x1, y1, x2, y2, ex, ey = x1 + x, y1 + y, x2 + x, y2 + y, ex + x, ey + y
            for s in range(1, steps + 1):
                t = s / steps
                mt = 1 - t
                poly.append((mt**3 * x + 3 * mt**2 * t * x1 + 3 * mt * t**2 * x2 + t**3 * ex,
                             mt**3 * y + 3 * mt**2 * t * y1 + 3 * mt * t**2 * y2 + t**3 * ey))
            x, y = ex, ey
        else:
            raise ValueError(f"unsupported path command {cmd}")
    if poly:
        polys.append(poly)
    return polys


def render_logo(size, colour):
    """The site logo as an RGBA image `size` px square, or None."""
    found = logo_paths()
    if not found or not found[1]:
        return None
    (vx, vy, vw, vh), paths = found
    ss = 4  # supersample for smooth edges
    scale = size * ss / max(vw, vh)
    out = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    for d, opacity in paths:
        mask = Image.new("L", out.size, 0)
        md = ImageDraw.Draw(mask)
        for poly in path_polygons(d):
            md.polygon([((px - vx) * scale, (py - vy) * scale) for px, py in poly], fill=int(255 * opacity))
        layer = Image.new("RGBA", out.size, colour)
        layer.putalpha(mask)
        out = Image.alpha_composite(out, layer)
    return out.resize((size, size), Image.LANCZOS)


def load_font(filenames, size):
    for name, index in filenames:
        path = find_font(name)
        if path:
            return ImageFont.truetype(path, size, index=index)
    return ImageFont.load_default(size)


# --- front matter --------------------------------------------------------------

FM_RE = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*\n", re.S)


def read_front_matter(text):
    m = FM_RE.match(text)
    if not m:
        return None, None
    return yaml.safe_load(m.group(1)) or {}, m


def set_featured(text, match):
    """Set `featured:` in the front matter, editing the text in place so the
    rest of the front matter keeps its formatting."""
    fm = match.group(1)
    line = f"featured: {CARD_NAME}"
    if re.search(r"^featured:.*$", fm, re.M):
        fm = re.sub(r"^featured:.*$", line, fm, count=1, flags=re.M)
    else:
        fm = fm.rstrip("\n") + "\n" + line
    return f"---\n{fm}\n---\n" + text[match.end():]


# --- rendering -----------------------------------------------------------------

def wrap(draw, text, font, max_width):
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if draw.textlength(trial, font=font) <= max_width or not current:
            current = trial
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def fit_title(draw, title, max_width, max_height):
    """Largest font size (down to a floor) whose wrapped title fits the box."""
    for size in range(84, 39, -4):
        font = load_font(TITLE_FONTS, size)
        lines = wrap(draw, title, font, max_width)
        line_height = int(size * 1.18)
        if len(lines) * line_height <= max_height and all(
            draw.textlength(line, font=font) <= max_width for line in lines
        ):
            return font, lines, line_height
    # Still too long: truncate at the smallest size.
    max_lines = max(1, max_height // line_height)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = lines[-1].rstrip(" ,.;:") + "…"
    for index, line in enumerate(lines):
        if draw.textlength(line, font=font) > max_width:
            end = len(line) - 1
            while draw.textlength(line[:end].rstrip() + "…", font=font) > max_width:
                end -= 1
            lines[index] = line[:end].rstrip() + "…"
    return font, lines, line_height


def render_card(title, subtitle, out_path):
    colours = theme_colours()
    img = Image.new("RGB", (WIDTH, HEIGHT), colours["bg-body"])
    draw = ImageDraw.Draw(img)
    for y in range(7, HEIGHT, 15):
        for x in range(7, WIDTH, 15):
            draw.point((x, y), fill=colours["journal-line"])

    with Image.open(BIRCH) as artwork:
        width = round(HEIGHT * artwork.width / artwork.height)
        birch = artwork.resize((width, HEIGHT), Image.Resampling.LANCZOS)
        img.paste(birch, (0, 0), birch)

    left, right = width + 42, WIDTH - MARGIN
    small = load_font(MONO_FONTS, 24)
    logo = render_logo(LOGO_SIZE, colours["link-color"])
    if logo:
        img.paste(logo, (left, 41), logo)
    draw.text((left + LOGO_SIZE + 10, 82), SITE_LABEL.upper(), font=small,
              fill=colours["link-color"], anchor="lm")
    draw.line((left, 126, right, 126), fill=colours["journal-line"], width=2)

    top, bottom = 153, HEIGHT - 123
    font, lines, line_height = fit_title(draw, title, right - left, bottom - top)
    y = top + (bottom - top - len(lines) * line_height) // 2
    for line in lines:
        draw.text((left, y), line, font=font, fill=colours["text-primary"], anchor="lt")
        y += line_height

    if subtitle:
        draw.line((left, HEIGHT - 100, right, HEIGHT - 100), fill=colours["journal-line"], width=2)
        draw.text((left, HEIGHT - 67), subtitle.upper(), font=small,
                  fill=colours["text-muted"], anchor="lm")

    img.save(out_path, "PNG", optimize=True)


# --- post handling -------------------------------------------------------------

def is_tracked(path):
    r = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)],
                       cwd=REPO, capture_output=True)
    return r.returncode == 0


def to_bundle(md, dry_run):
    """foo.md -> foo/index.md. Returns the new index.md path."""
    bundle = md.with_suffix("")
    index = bundle / "index.md"
    if bundle.exists():
        raise RuntimeError(f"{bundle} already exists, can't convert {md.name} to a bundle")
    if dry_run:
        return index
    bundle.mkdir()
    if is_tracked(md):
        subprocess.run(["git", "mv", str(md), str(index)], cwd=REPO, check=True)
    else:
        md.rename(index)
    return index


def format_date(value):
    if isinstance(value, (date, datetime)):
        return value.strftime("%-d %B %Y")
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%-d %B %Y")
        except ValueError:
            return value
    return ""


def process(md, force, dry_run):
    rel = md.relative_to(REPO) if md.is_relative_to(REPO) else md
    if md.name == "_index.md":
        return "skip", f"{rel}: section page"
    text = md.read_text(encoding="utf-8")
    fm, match = read_front_matter(text)
    if fm is None:
        return "skip", f"{rel}: no YAML front matter"
    title = (fm.get("title") or "").strip()
    if not title:
        return "skip", f"{rel}: no title"

    is_bundle = md.name == "index.md"
    if is_bundle:
        photos = [p for p in md.parent.iterdir()
                  if p.suffix.lower() in IMAGE_EXTS and p.name != CARD_NAME]
        if photos:
            return "skip", f"{rel}: already has a photo ({photos[0].name})"
        if (md.parent / CARD_NAME).exists() and not force:
            return "skip", f"{rel}: already has {CARD_NAME} (use --force to redo)"

    subtitle = format_date(fm.get("date"))
    if dry_run:
        action = "convert to bundle, " if not is_bundle else ""
        return "would", f"{rel}: {action}generate card for “{title}”"

    if not is_bundle:
        md = to_bundle(md, dry_run)
    render_card(title, subtitle, md.parent / CARD_NAME)
    text = md.read_text(encoding="utf-8")
    fm, match = read_front_matter(text)
    md.write_text(set_featured(text, match), encoding="utf-8")
    new_rel = md.relative_to(REPO) if md.is_relative_to(REPO) else md
    return "done", f"{new_rel.parent}/{CARD_NAME}: “{title}”"


def collect(paths):
    for p in paths:
        p = Path(p).resolve()
        if p.is_dir():
            if (p / "index.md").exists():
                yield p / "index.md"
                continue
            for md in sorted(p.rglob("*.md")):
                # Skip markdown that lives inside another post's bundle.
                if md.name == "index.md" or md.name == "_index.md" or not (md.parent / "index.md").exists():
                    yield md
        elif p.suffix == ".md":
            yield p
        else:
            print(f"skip {p}: not a markdown file or directory", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="post files, bundle folders, or section folders")
    ap.add_argument("--force", action="store_true", help=f"regenerate an existing {CARD_NAME}")
    ap.add_argument("-n", "--dry-run", action="store_true", help="show what would happen, change nothing")
    ap.add_argument("-q", "--quiet", action="store_true", help="don't list skipped posts")
    args = ap.parse_args()

    counts = {"done": 0, "would": 0, "skip": 0}
    for md in collect(args.paths):
        try:
            status, msg = process(md, args.force, args.dry_run)
        except Exception as e:  # keep going over a batch
            status, msg = "skip", f"{md}: error: {e}"
        counts[status] += 1
        if status != "skip" or not args.quiet:
            print(f"{status:>5}  {msg}")
    print(f"\n{counts['done']} generated, {counts['would']} would generate, {counts['skip']} skipped")


if __name__ == "__main__":
    main()
