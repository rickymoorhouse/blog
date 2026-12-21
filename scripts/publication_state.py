"""Build a public version inventory and check it against production, never public/."""
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote, unquote

import yaml

SITE = "https://rickymoorhouse.uk"
DELIVERY = {"atUri", "documentHash", "bookHiveHash", "bookHiveUri", "hiveId",
            "blueskyUri", "blueskyHash", "bsky"}
ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / ".preview/publication-history.json"
STAMP = re.compile(rb'<meta name="?publication-source"? content="?([a-f0-9]{64})"?\s*/?>')


def supports_standard_site(path):
    return str(path).removeprefix("content/").startswith(("blog/", "shows/"))


def digest(text):
    return sha256(text.encode()).hexdigest()


def authored(fields):
    return {k: v for k, v in fields.items() if k not in DELIVERY}


def source(text):
    if text.endswith("\n---"):
        text += "\n"
    header, sep, body = text.removeprefix("---\n").partition("\n---\n")
    if not sep or not text.startswith("---\n"):
        raise ValueError("Expected YAML front matter")
    fields = yaml.safe_load(header)
    if not isinstance(fields, dict):
        raise ValueError("Invalid front matter")
    return fields, digest(json.dumps(authored(fields), sort_keys=True, default=str) + "\n" + body)


def reading_version(work, event):
    return digest(json.dumps([authored(work), authored(event)], sort_keys=True))


class Gallery(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a" and "glightbox" in attrs.get("class", "").split():
            self.urls.append(attrs["href"])


def photo_files(path):
    formats = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".avif", ".tif", ".tiff", ".bmp", ".svg"}
    return {file.relative_to(path.parent).as_posix(): sha256(file.read_bytes()).hexdigest()
            for file in sorted(path.parent.rglob("*"))
            if file.suffix.lower() in formats and file.is_file()}


def photo_version(version, files):
    return digest(version + json.dumps(list(files.items())))


def rendered_images(path, html, destination, files):
    gallery = Gallery()
    gallery.feed(html.decode())
    images = []
    for url in gallery.urls:
        target = (destination / unquote(url).lstrip("/")).resolve()
        if not target.is_relative_to(destination.resolve()):
            raise ValueError(f"Invalid photo URL in {path}")
        images.append(dict(url=url, hash=sha256(target.read_bytes()).hexdigest()))
    if not files or [(Path(unquote(i["url"])).name, i["hash"]) for i in images] != [
            (Path(name).name, value) for name, value in files.items()]:
        raise ValueError(f"Rendered photo order or content differs from {path}")
    return images


def build(destination):
    # Only pages Hugo actually emitted get entries. Do not expose source paths.
    sources = {digest(p.relative_to("content").as_posix()): p
               for p in Path("content").rglob("*.md")}
    entries = {}
    events = json.loads(Path("data/reading/events.json").read_text())
    books = json.loads(Path("data/reading/catalogue.json").read_text())
    for page in destination.rglob("*.html"):
        html = page.read_bytes()
        match = STAMP.search(html)
        if not match:
            continue
        key = match[1].decode()
        path = sources[key]
        text = path.read_text()
        if not text.startswith("---\n"):
            continue  # Not a supported Atmosphere source
        _, version = source(text)
        url = "/" + quote(page.relative_to(destination).as_posix().removesuffix("index.html"), safe="/%-._~")
        if path.parts[1] == "photos" and path.name == "index.md":
            files = photo_files(path)
            images = rendered_images(path, html, destination, files)
            version = photo_version(version, files)
            entries[key] = dict(url=url, version=version, images=images)
        elif path.parent == Path("content/reading"):
            reads = {digest(k): reading_version(books[e["book"]], e)
                     for k, e in events.items() if str(e["year"]) == path.stem}
            version = digest(version + json.dumps(reads, sort_keys=True))
            entries[key] = dict(url=url, version=version, reads=reads)
        else:
            entries[key] = dict(url=url, version=version)
        marker = f'<meta name="publication-version" content="{version}">'.encode()
        page.write_bytes(html[:match.start()] + marker + html[match.end():])
    if not entries:
        raise ValueError("No publication markers found")
    manifest = {"schema": 1, "pages": entries}
    (destination / "publication.json").write_text(json.dumps(manifest, sort_keys=True))
    print(f"Recorded {len(entries)} rendered pages")


def fetch(path):
    connection = HTTPSConnection("rickymoorhouse.uk", timeout=8)
    try:
        connection.request("GET", path, headers={"Cache-Control": "no-cache"})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def deployed(*, deployment=None):
    try:
        code, body = fetch("/publication.json")
        manifest = json.loads(body) if code == 200 else {}
        if deployment is not None and manifest.get("deployment") != deployment:
            return None
        pages = manifest.get("pages")
        if manifest.get("schema") != 1 or not isinstance(pages, dict) or not pages:
            return None
        for key, record in pages.items():
            if not re.fullmatch("[a-f0-9]{64}", key) or not isinstance(record, dict):
                return None
            url = record.get("url")
            if (not isinstance(url, str) or not url.startswith("/") or url.startswith("//")
                    or not isinstance(record.get("reads", {}), dict)
                    or not isinstance(record.get("version"), str)
                    or not re.fullmatch("[a-f0-9]{64}", record["version"])):
                return None
        return pages
    except (OSError, HTTPException, ValueError, AttributeError):
        return None


def history(pages):
    seen = set(json.loads(HISTORY.read_text())) if HISTORY.exists() else set()
    if pages and seen.union(pages) != seen:
        HISTORY.parent.mkdir(exist_ok=True)
        seen.update(pages)
        HISTORY.write_text(json.dumps(sorted(seen)))
    return seen


def state(key, text, pages, seen=(), files=None):
    try:
        fields, version = source(text)
        fields = {k.lower(): v for k, v in fields.items()}
        if key.startswith("photos/") and Path(key).name != "index.md" and fields.get("link"):
            return "External"
        if fields.get("draft"):
            return "Draft"
        date = fields.get("publishdate") or fields.get("date")
        if date:
            stamp = datetime.fromisoformat(str(date).replace("Z", "+00:00"))
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            if stamp > datetime.now(timezone.utc):
                return "Scheduled"
    except (yaml.YAMLError, ValueError, TypeError, AttributeError):
        return "Unknown"
    if pages is None:
        return "Unknown"
    entry = pages.get(digest(key))
    if key.startswith("photos/"):
        if not any("images" in item for item in pages.values()):
            return "Unknown"
        if entry and not entry.get("images"):
            return "Unknown"
        if files is None:
            files = photo_files(ROOT / "content" / key)
        version = photo_version(version, files)
    if not entry:
        return "Missing" if digest(key) in seen else "Unpublished"
    return "Live" if entry["version"] == version else "Changed"


def checked_page(entry):
    try:
        code, html = fetch(entry["url"])
        if code in (404, 410):
            return "Missing", None
        if code == 200:
            marker = re.search(rb'<meta name="publication-version" content="([a-f0-9]{64})">', html)
            if marker:
                if marker[1].decode() == entry["version"]:
                    return "Live", html
                return "Changed", None
    except (HTTPException, OSError, ValueError):
        pass
    return "Unknown", None


def verify(entry):
    return checked_page(entry)[0]


def check_item(item, files, pages):
    if item.body:
        key = item.path.removeprefix("content/")
        result = state(key, files[item.path], pages)
        if result != "Live":
            return result
        entry = pages[digest(key)]
        result = verify(entry)
        if result != "Live":
            return result
        item.url = SITE + entry["url"]
    if item.reading:
        if pages is None:
            return "Unknown"
        work, event = item.reading
        annual = pages.get(digest(f"reading/{event['year']}.md"))
        if not annual:
            return "Unpublished"
        if annual.get("reads", {}).get(digest(item.event_id)) != reading_version(work, event):
            return "Changed"
        return verify(annual)
    return "Live" if item.body else "Unknown"


if __name__ == "__main__":
    build(Path(sys.argv[1]))
