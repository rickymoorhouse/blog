"""Compare the public Standard.site collection with local delivery receipts."""
from collections import Counter, defaultdict
from urllib.parse import unquote, urlsplit

import click

from atmosphere import BLOG_DID
from bookhive_check import library
from publication_state import SITE, digest, supports_standard_site


def route(url):
    parsed = urlsplit(url or "")
    if parsed.netloc and parsed.hostname != urlsplit(SITE).hostname:
        return None
    return unquote(parsed.path).rstrip("/") or None


def documents():
    did = BLOG_DID.split("/")[2]
    records = library(did, "site.standard.document")
    result = {}
    for record in records:
        uri, value = record["uri"], record["value"]
        if uri in result or value.get("site") != BLOG_DID:
            raise ValueError("Duplicate document or unexpected publication")
        result[uri] = value
    return result


def scan():
    try:
        return documents()
    except (click.ClickException, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Standard.site lookup failed: {error}")
        return None


def compare(sources, records, pages, remote):
    """Return a state and candidate URI per source, plus unassigned remote records."""
    paths, owners = defaultdict(set), defaultdict(set)
    mapped = {}
    for key, record in records.items():
        uri = record.get("destinations", {}).get("standard-site", {}).get("uri")
        if uri:
            mapped[key] = uri
            owners[uri].add(key)
    for uri, doc in (remote or {}).items():
        path = route(doc.get("canonicalUrl") or doc.get("path"))
        if path:
            paths[path].add(uri)
    local = {key: route((pages or {}).get(digest(key), {}).get("url")) for key, _, _ in sources}
    counts = Counter(local.values())
    result, assigned = {}, set()
    for key, legacy, _ in sources:
        uri = mapped.get(key)
        path = local[key]
        matches = paths.get(path, set())
        if not supports_standard_site(key):
            state = "Not applicable"
            if uri in (remote or {}):
                assigned.add(uri)
        elif remote is None:
            state = "Unknown"
        elif (legacy and uri and legacy != uri) or len(owners[uri]) > 1 or len(matches) > 1:
            state = "Check map"
        elif uri:
            if matches and uri not in matches:
                state = "Check map"
            elif uri in remote:
                state = "Verified"
                assigned.add(uri)
            else:
                state = "Missing remotely"
        elif matches:
            uri = next(iter(matches))
            state = "Check map" if counts[path] > 1 or owners[uri] or (legacy and legacy != uri) else "Unrecorded"
            if state == "Unrecorded":
                assigned.add(uri)
        elif legacy:
            state = "Check map"
        else:
            state = "Unpublished" if path else "Unknown"
        result[key] = state, uri
    return result, set(remote or {}) - assigned
