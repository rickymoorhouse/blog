"""Compare the published Silver Birch cards with the editor's chosen content paths."""
import csv
from html.parser import HTMLParser
import io
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit

import yaml


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_card = False
        self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "article":
            self.in_card = "featured-card" in attrs.get("class", "").split()
        if self.in_card and tag == "a":
            self.links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "article":
            self.in_card = False


def main():
    config = yaml.safe_load(Path("config.yaml").read_text())
    selection = config["params"].get("silverBirch", {}).get("featured")
    if selection is None:
        print("No explicit selection. The theme uses sticky entries.")
        return
    # Content paths can differ from public URLs because of slugs and permalinks.
    listing = subprocess.check_output([os.getenv("HUGO_BIN", "hugo"), "list", "all"], text=True)
    routes = {}
    for row in csv.DictReader(io.StringIO(listing)):
        path = row["path"].removeprefix("content/").removesuffix(".md").removesuffix("/index")
        routes["/" + path] = urlsplit(row["permalink"]).path
    expected = [routes[path.rstrip("/")] for path in selection]
    cards = Cards()
    cards.feed((Path(sys.argv[1]) / "index.html").read_text())
    if cards.links != expected:
        raise SystemExit(f"Expected selected entries {expected}, got {cards.links}")
    print(f"Verified {len(expected)} selected journal entries.")


if __name__ == "__main__":
    main()
