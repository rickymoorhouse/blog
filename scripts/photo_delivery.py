"""Shared preparation and live-source checks for photo destinations."""
from dataclasses import dataclass
from hashlib import sha256
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
import secrets
import subprocess
import time
from urllib.parse import unquote, urljoin, urlsplit

import publication_state as pub


@dataclass(frozen=True)
class Photo:
    name: str
    source_hash: str
    data: bytes
    alt: str


def tid():
    alphabet = "234567abcdefghijklmnopqrstuvwxyz"
    value = (time.time_ns() // 1000 << 10) | secrets.randbits(10)
    return "".join(alphabet[(value >> shift) & 31] for shift in range(60, -1, -5))


class SocialImage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and attrs.get("property") == "og:image":
            self.urls.append(attrs.get("content") or "")


def collage_url(entry):
    state, html = pub.checked_page(entry)
    if state != "Live":
        raise ValueError("Cannot verify the live collage page")
    parser = SocialImage()
    parser.feed(html.decode())
    if len(parser.urls) != 1:
        raise ValueError("Expected one og:image for the collage")
    page = urlsplit(pub.SITE + entry["url"])
    image = urlsplit(urljoin(page.geturl(), parser.urls[0]))
    path = Path(unquote(image.path))
    if (image.scheme != "https" or image.netloc != urlsplit(pub.SITE).netloc
            or path.parent != Path(unquote(page.path)) or "_hu_" not in path.name
            or path.suffix.lower() not in (".jpg", ".jpeg") or image.query or image.fragment):
        raise ValueError("Expected a generated collage JPEG on the photo page")
    return image.geturl()


def collage_image(entry):
    from PIL import Image
    path = urlsplit(collage_url(entry)).path
    code, data = pub.fetch(path)
    if code != 200:
        raise ValueError("Published collage unavailable")
    with Image.open(BytesIO(data)) as image:
        if image.format != "JPEG":
            raise ValueError("Expected a JPEG collage")
        image.load()
        if image.info or len(data) > 2_000_000:
            data = export(BytesIO(data), max_bytes=2_000_000)
    return path, data


def verify_sources(key, photos):
    path = pub.ROOT / "content" / key
    pages = pub.deployed()
    files = pub.photo_files(path)
    if pub.state(key, path.read_text(), pages, files=files) != "Live":
        raise ValueError("Website changed or unavailable")
    entry = pages[pub.digest(key)]
    if pub.verify(entry) != "Live":
        raise ValueError("Live page changed")
    for photo in photos:
        image = path.parent / photo.name
        tracked = subprocess.check_output(["git", "--literal-pathspecs", "ls-files", "-z", "--", str(image)], cwd=pub.ROOT)
        if not tracked or image.is_symlink() or not image.resolve().is_relative_to(path.parent.resolve()):
            raise ValueError("Select a tracked original in this bundle")
        if files.get(photo.name) != photo.source_hash:
            raise ValueError("Original changed")
        matches = [i for i in entry["images"] if Path(unquote(i["url"])).name == Path(photo.name).name]
        if len(matches) != 1 or matches[0]["hash"] != photo.source_hash:
            raise ValueError("Missing or ambiguous published original")
        url = matches[0]["url"]
        if not url.startswith("/") or url.startswith("//"):
            raise ValueError("Unexpected image URL")
        code, data = pub.fetch(url)
        if code != 200 or sha256(data).hexdigest() != photo.source_hash:
            raise ValueError("Published image unavailable or changed")
    return pub.SITE + entry["url"]


def export(path, *, max_bytes=1_000_000, max_edge=2000):
    from PIL import Image, ImageOps
    with Image.open(path) as original:
        if original.format not in ("JPEG", "MPO"):
            raise ValueError("Only JPEG originals are supported in this preview")
        original.seek(0)  # Only the primary frame, excluding auxiliary images.
        image = ImageOps.exif_transpose(original).convert("RGB")
    image.thumbnail((max_edge, max_edge))
    image.info.clear()
    for quality in (92, 86, 80, 74, 68, 62):
        output = BytesIO()
        image.save(output, "JPEG", quality=quality, optimize=True)
        if output.tell() <= max_bytes:
            return output.getvalue()
    raise ValueError(f"Cannot fit {getattr(path, 'name', 'image')} within the image limit")


def selection(local, requested):
    saved = [item["source"] for item in local["receipt"].get("items", [])]
    names = requested or saved
    if not names:
        raise ValueError("Select at least one image with --image FILENAME")
    if len(set(names)) != len(names) or any(name not in local["files"] for name in names):
        raise ValueError("Choose distinct filenames from this photo bundle")
    return names


