"""Build disposable performance articles and check their HTML and Markdown output."""

import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
IMAGE = ROOT / "content/shows/2026-09-06-passenger/IMG_2509.jpeg"
PROSE = """First paragraph.

{{< photofull src="stage.jpg" alt="Singer [centre]" caption="Opening number" tape=true >}}

{{< photopair src1="left.jpg" alt1="Guitarist" caption1="First caption" src2="right.jpg" alt2="Drummer" caption2="Second caption" >}}

{{< photoinline src="detail.jpg" alt="Programme cover" tape=true >}}

{{< photorow src1="row-left.jpg" alt1="Wide photograph" src2="row-right.jpg" caption2="Tall photograph" src3="row-third.jpg" src4="row-fourth.jpg" >}}

{{< fig "auto-one.jpg" >}}
{{< fig "auto-two.jpg" >}}

Separate paragraph.

{{< fig "auto-three.jpg" >}}
{{< fig src="sized.jpg" width="220" align="right" >}}
{{< fig "auto-four.jpg" >}}

![Photograph from Markdown](markdown.jpg)

<a href="remaining.jpg">An ordinary photo link</a>
"""


def write_article(content, slug, body, images, hide=False):
    bundle = content / "shows" / slug
    bundle.mkdir(parents=True)
    front_matter = """---
title: Performance fixture
date: 2026-01-10
show_kind: Concert
location: The Hall
town: Brighton
rating: 4.5
bestRating: 5
"""
    (bundle / "index.md").write_text(
        front_matter + f"hideImages: {str(hide).lower()}\n---\n\n" + body
    )
    for image in images:
        shutil.copyfile(IMAGE, bundle / image)


def check_output(output):
    performance = output / "shows" / "mixed"
    html = (performance / "index.html").read_text()
    for layout in ("full", "pair", "inline", "row"):
        assert f'class="journal-article-photos journal-article-photos--{layout}"' in html
    assert 'role="img" aria-label="Rated 4.5 out of 5"' in html
    assert '"@type": "MusicEvent"' in html
    assert "The Hall, Brighton" in html
    assert '<figcaption class="journal-photo-caption">Opening number</figcaption>' in html
    assert 'alt="Singer [centre]"' in html
    assert html.count('class="glightbox journal-photo-tape"') == 2
    assert html.count('data-gallery="article-photographs"') == 14
    assert html.count("journal-article-photos--row") == 2
    assert 'journal-inline-photo--right" style="width:220px"' in html
    assert '<figcaption class="journal-photo-caption">Tall photograph</figcaption>' in html
    gallery = html.split('<section class="journal-closing-photos"', 1)[1].split("</section>", 1)[0]
    assert re.findall(r'data-photo-source="([^"]+)"', gallery) == [
        "/journal/shows/mixed/remaining.jpg"
    ]

    markdown = (performance / "index.md").read_text()
    for filename in ("stage.jpg", "left.jpg", "right.jpg", "detail.jpg", "row-left.jpg", "row-right.jpg", "row-third.jpg", "row-fourth.jpg"):
        assert f"](https://example.org/journal/shows/mixed/{filename})" in markdown
    assert r"![Singer \[centre\]]" in markdown
    assert "Opening number" in markdown
    assert "First caption" in markdown and "Second caption" in markdown
    assert "journal-article-photos" not in markdown
    assert "journal-photo-tape" not in markdown

    for slug in ("hidden", "all-embedded", "no-images"):
        html = (output / "shows" / slug / "index.html").read_text()
        assert "journal-closing-photos" not in html, slug
        if slug != "no-images":
            assert 'alt="Singer [centre]"' in html, slug


def main():
    with TemporaryDirectory() as directory:
        scratch = Path(directory)
        content = scratch / "content"
        images = ["stage.jpg", "left.jpg", "right.jpg", "detail.jpg", "markdown.jpg",
                  "row-left.jpg", "row-right.jpg", "row-third.jpg", "row-fourth.jpg",
                  "auto-one.jpg", "auto-two.jpg", "auto-three.jpg", "auto-four.jpg", "sized.jpg"]
        write_article(content, "mixed", PROSE, images + ["remaining.jpg", "featured-card.png"])
        write_article(content, "hidden", PROSE, images + ["remaining.jpg"], hide=True)
        write_article(content, "all-embedded", PROSE, images)
        write_article(content, "no-images", "Performance notes.", [])
        (content / "shows" / "_index.md").write_text("---\ntitle: Shows\nmenu: main\n---\n")
        output = scratch / "public"
        subprocess.run(
            [
                "hugo", "--theme", "silver-birch", "--contentDir", str(content),
                "--destination", str(output), "--noBuildLock", "--disableKinds", "home",
                "--baseURL", "https://example.org/journal/",
            ],
            cwd=ROOT,
            env=os.environ | {"HUGO_RESOURCEDIR": str(scratch / "resources")},
            check=True,
        )
        check_output(output)
    print("Performance photograph checks passed.")


if __name__ == "__main__":
    main()
