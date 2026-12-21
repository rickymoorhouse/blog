"""Compare the dedicated Bunny blog zone with a complete Hugo build."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import threading
from urllib.parse import quote

ZONE = "rm-uk-standard"
ZONE_ID = 923151
HOST = "uk.storage.bunnycdn.com"
LOCAL = threading.local()


def request(method, path):
    if not hasattr(LOCAL, "connection"):
        LOCAL.connection = HTTPSConnection(HOST, timeout=30)
    url = f"/{ZONE}/" + quote(path, safe="/")
    LOCAL.connection.request(method, url, headers={"AccessKey": os.environ["BUNNYCDN_PASSWORD"]})
    response = LOCAL.connection.getresponse()
    body = response.read()
    allowed = (200,) if method == "GET" else (200, 201, 204, 404)
    if response.status not in allowed:
        raise RuntimeError(f"Bunny {method} {path!r} returned {response.status}")
    return body


def listing(directory):
    entries = json.loads(request("GET", directory))
    if not isinstance(entries, list):
        raise ValueError(f"Invalid listing for {directory!r}")
    children = []
    files = {}
    for entry in entries:
        name = entry["ObjectName"]
        if (entry["StorageZoneId"] != ZONE_ID or entry["StorageZoneName"] != ZONE
                or type(entry["IsDirectory"]) is not bool or not isinstance(name, str)
                or name in ("", ".", "..") or "/" in name or "\\" in name or "\x00" in name):
            raise ValueError(f"Unexpected Bunny listing entry in {directory!r}")
        path = directory + name
        if entry["IsDirectory"]:
            children.append(path + "/")
        else:
            files[path] = entry["Length"]
    return children, files


def remote_files():
    # Complete the entire inventory before issuing any deletes.
    pending = [""]
    result = {}
    with ThreadPoolExecutor(max_workers=6) as pool:
        while pending:
            level, pending = pending, []
            for children, files in pool.map(listing, level):
                pending.extend(children)
                result.update(files)
    return result


def local_files(root):
    if root.is_symlink():
        raise ValueError("Refusing a symlinked build directory")
    files = {}
    for path in root.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Symlink in build: {path}")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path.stat().st_size
    for name in ("index.html", "publication.json", "feed.json", "pagefind/pagefind.js",
                 ".well-known/following.opml"):
        if not files.get(name):
            raise ValueError(f"Incomplete build: missing or empty {name}")
    manifest = json.loads((root / "publication.json").read_bytes())
    if manifest.get("schema") != 1 or not manifest.get("pages"):
        raise ValueError("Invalid publication manifest")
    return files


def mirror(root, *, apply=False):
    local = local_files(root)
    remote = remote_files()
    obsolete = sorted(remote.keys() - local.keys())
    unmatched = [name for name, size in local.items() if remote.get(name) != size]
    print(f"Build: {len(local)} files. Missing or different size: {len(unmatched)}. Remote only: {len(obsolete)}.")
    if apply:
        if unmatched:
            raise RuntimeError(f"Incomplete upload, refusing cleanup. Check {unmatched[:5]}")
        if request("GET", "publication.json") != (root / "publication.json").read_bytes():
            raise RuntimeError("Storage manifest differs from build, refusing cleanup")
    for path in obsolete:
        print("Deleting" if apply else "Would delete", repr(path), flush=True)
        if apply:
            request("DELETE", path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check-build", action="store_true")
    mode.add_argument("--after-upload", action="store_true")
    args = parser.parse_args()
    if os.environ.get("BUNNYCDN_USERNAME", ZONE) != ZONE:
        parser.error(f"Mirror restricted to {ZONE}")
    if args.check_build:
        local_files(Path("public"))
    else:
        mirror(Path("public"), apply=args.after_upload)
