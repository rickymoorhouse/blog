"""Read-only comparison of public Bluesky posts with local publication identities."""
from collections import defaultdict
from http.client import HTTPException
import re
from urllib.parse import urlsplit

import click

from bluesky_publish import COLLECTION
from post_publish import public_records
import publication_state as pub
from standard_inventory import route
from standard_restore import DID, record_key

PREFIX = f"at://{DID}/{COLLECTION}/"
STATES = ("Matched", "Unrecorded", "Review", "Local only", "Missing remotely", "Unknown", "Not applicable")


def scan():
    try:
        rows = public_records(COLLECTION)
        result = {}
        for uri, row in rows.items():
            value = row["value"]
            if value.get("$type") != COLLECTION or not isinstance(value.get("text"), str):
                raise ValueError("Incomplete Bluesky post")
            result[uri] = references(value)
        return result
    except (click.ClickException, HTTPException, OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"Bluesky scan incomplete: {error}")
        return None


def references(value):
    paths, documents = set(), set()

    def link(url):
        if not url:
            return
        try:
            parsed = urlsplit(url)
            if parsed.scheme in ("http", "https") and parsed.hostname == urlsplit(pub.SITE).hostname:
                if path := route(url):
                    paths.add(path)
        except ValueError:
            pass  # Unparseable free text cannot establish a match.

    for facet in value.get("facets", []):
        for feature in facet["features"]:
            link(feature.get("uri"))
    for url in re.findall(r'https?://[^\s<>"“”]+', value["text"]):
        link(url.rstrip(".,;:!?)]}’'"))
    embed = value.get("embed", {})
    external = embed.get("media", embed).get("external", {})
    link(external.get("uri"))
    for ref in external.get("associatedRefs", []):
        if "/site.standard.document/" in ref["uri"]:
            documents.add(ref["uri"])
    return paths, documents, "reply" in value, value.get("createdAt", "")[:10]


def compare(sources, records, pages, checks, remote):
    paths, docs, owners = defaultdict(set), defaultdict(set), defaultdict(set)
    candidates = defaultdict(dict)
    review = set()
    saved = {}
    excluded_replies = {}
    for key, row in records.items():
        receipt = row.get("destinations", {}).get("bluesky")
        if receipt is None:
            continue
        uri = receipt.get("uri") or ""
        try:
            record_key(uri, PREFIX)
        except ValueError:
            review.add(key)
            continue
        owners[uri].add(key)
        saved[key] = uri
        excluded_replies[key] = set(receipt.get("excludedReplies", []))
    for key, legacy_doc, header in sources:
        entry = (pages or {}).get(pub.digest(key))
        if entry and (path := route(entry["url"])):
            paths[path].add(key)
        doc = records.get(key, {}).get("destinations", {}).get("standard-site", {}).get("uri")
        state, checked = checks[key]
        for uri in (doc, legacy_doc, checked if state in ("Verified", "Unrecorded") else None):
            if uri:
                docs[uri].add(key)
        for field, value in re.findall(r"""^(bsky|blueskyUri):[ \t]*['"]?([^'"\s]+)""", header, re.M):
            uri = PREFIX + value if field == "bsky" else value
            if saved.get(key, uri) != uri or (key not in saved and uri not in (remote or {})):
                review.add(key)
            owners[uri].add(key)

    for uri, (links, refs, reply, date) in (remote or {}).items():
        linked = {key for path in links for key in paths[path]}
        referenced = {key for ref in refs for key in docs[ref]}
        # A reviewed reply is excluded only for its source and a present mapped root.
        if reply and not refs and not owners[uri]:
            linked = {key for key in linked if saved.get(key) not in remote
                      or uri not in excluded_replies.get(key, ())}
        keys = owners[uri] | linked | referenced
        if len(keys) > 1 or reply or len(refs) > 1 or (refs and not referenced):
            review.update(keys)
        for key in keys:
            reasons = ["Mapped"] if saved.get(key) == uri else []
            if key in linked:
                reasons.append("Blog URL")
            if key in referenced:
                reasons.append("Standard.site")
            if not reasons:
                reasons.append("Record ID")
            if reply:
                reasons.append("Reply")
            candidates[key][uri] = " · ".join(filter(None, [date, *reasons]))

    report = {}
    for key, _, _ in sources:
        matches = candidates[key]
        if key.startswith("photos/") and not key.endswith("/index.md"):
            state = "Not applicable"
        elif remote is None:
            state = "Unknown"
        elif key in review or len(matches) > 1 or (matches and key in saved and saved[key] not in matches):
            state = "Review"
        elif key in saved:
            state = "Matched" if saved[key] in matches else "Missing remotely"
        elif matches:
            state = "Unrecorded"
        elif pages is None:
            state = "Unknown"
        else:
            state = "Local only"
        report[key] = state, matches
    return report
