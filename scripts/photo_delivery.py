"""Shared preparation and live-source checks for photo destinations."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
from urllib.parse import unquote

import publication_state as pub


@dataclass(frozen=True)
class Photo:
    name: str
    source_hash: str
    data: bytes
    alt: str


def verify_source(key, photo):
    path = pub.ROOT / "content" / key
    image = path.parent / photo.name
    tracked = subprocess.check_output(["git", "ls-files", "-z", "--", str(image)], cwd=pub.ROOT)
    if not tracked or image.is_symlink() or not image.resolve().is_relative_to(path.parent.resolve()):
        raise ValueError("Select a tracked original in this bundle")
    pages = pub.deployed()
    files = pub.photo_files(path)
    if pub.state(key, path.read_text(), pages, files=files) != "Live":
        raise ValueError("Website changed or unavailable")
    entry = pages[pub.digest(key)]
    if pub.verify(entry) != "Live" or files.get(photo.name) != photo.source_hash:
        raise ValueError("Live page or original changed")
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
    raise ValueError(f"Cannot fit {path.name} within the image limit")


def selection(local, requested):
    saved = [item["source"] for item in local["receipt"].get("items", [])]
    names = requested or saved
    if not names:
        raise ValueError("Select at least one image with --image FILENAME")
    if len(set(names)) != len(names) or any(name not in local["files"] for name in names):
        raise ValueError("Choose distinct filenames from this photo bundle")
    return names


