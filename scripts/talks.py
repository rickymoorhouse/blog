"""Sifa delivery matching, record preparation and read-only comparison CLI."""
from collections import Counter
from datetime import date
from difflib import SequenceMatcher
import json
import re
import unicodedata
from urllib.parse import urlsplit

import click

from atmosphere import BLOG_DID
from bookhive_check import library
from publication_state import ROOT, SITE, digest, source

PRESENTATION = "id.sifa.profile.presentation"
DELIVERY = "id.sifa.profile.presentationDelivery"


def local_talks():
    for path in sorted((ROOT / "content/talks").rglob("*.md")):
        if path.name == "_index.md":
            continue
        fields, _ = source(path.read_text())
        if not fields.get("draft"):
            yield {"path": path.relative_to(ROOT).as_posix(), "title": fields["title"],
                   "date": str(fields["date"])[:10], "location": fields.get("location")}


def deliveries(presentations, events):
    titles = {row["uri"]: row["value"]["title"] for row in presentations}
    for row in events:
        event = row["value"]
        ref = event.get("presentationRef", {}).get("uri")
        yield {"uri": row["uri"], "presentationUri": ref,
               "title": titles.get(ref) or event.get("title") or "",
               "date": event.get("date"), "event": event.get("eventName"),
               "location": event.get("location")}


def normal(title):
    title = re.sub(r"^(webinar|workshop):\s*", "", title.strip(), flags=re.I)
    return "".join(c for c in unicodedata.normalize("NFKD", title.casefold()) if c.isalnum())


def nearby(left, right):
    if not right:
        return False
    if len(right) in (4, 7):
        return left.startswith(right)
    return abs((date.fromisoformat(left) - date.fromisoformat(right)).days) <= 7


def compare(talks, events):
    """Only a unique title and day match in both directions is a match."""
    pairs = [(normal(t["title"]), t["date"]) for t in talks]
    counts = Counter(pairs)
    used = set()
    for talk, (title, day) in zip(talks, pairs):
        exact = [e for e in events if title and normal(e["title"]) == title and e["date"] == day]
        if len(exact) == 1 and counts[title, day] == 1:
            matches = exact
            state = "Matched"
        else:
            matches = exact or [e for e in events if title and (
                normal(e["title"]) == title or (not e["title"] and day == e["date"]) or
                (nearby(day, e["date"]) and
                 SequenceMatcher(None, title, normal(e["title"])).ratio() >= 0.8))]
            state = "Review" if matches else "Local only"
        used.update(e["uri"] for e in matches)
        yield {"state": state, "local": talk, "deliveries": matches}
    for event in events:
        if event["uri"] not in used:
            yield {"state": "Sifa only", "local": None, "deliveries": [event]}


PROFILE = "https://sifa.id/p/rickymoorhouse.uk#presentations"


def receipt(event):
    result = {"uri": event["uri"], "url": PROFILE}
    if event.get("presentationUri"):
        result["presentationUri"] = event["presentationUri"]
    return result


def reconcile(local, presentations, remote, records, pages):
    """Check title/date candidates against saved identities and existing backlinks."""
    events = list(deliveries(presentations.values(), remote.values()))
    mapped = {key: row.get("destinations", {}).get("sifa", {}) for key, row in records.items()}
    rows = {}
    used = set()
    for row in compare(local, events):
        if not row["local"]:
            continue
        key = row["local"]["path"].removeprefix("content/")
        saved = mapped.get(key, {})
        uri = saved.get("uri")
        path = (pages or {}).get(digest(key), {}).get("url")
        linked = {u for u, r in remote.items() if path and any(
            link["uri"].rstrip("/") == (SITE + path).rstrip("/")
            for link in r["value"].get("links", []))}
        candidates = {e["uri"] for e in row["deliveries"]}
        row["backlink"] = bool(linked) if path else None
        if (uri and candidates != {uri}) or (linked and linked != candidates):
            row["state"] = "Review"
            row["deliveries"] = [e for e in events if e["uri"] in candidates | linked | {uri}]
        if row["state"] == "Matched":
            event = row["deliveries"][0]
            ref = event["presentationUri"]
            if ((ref and ref not in presentations)
                    or (saved.get("presentationUri") and saved["presentationUri"] != ref)
                    or any(k != key and m.get("uri") == event["uri"] for k, m in mapped.items())):
                row["state"] = "Review"
        used.update(e["uri"] for e in row["deliveries"])
        rows[key] = row
    return rows, [e for e in events if e["uri"] not in used]


def scan(records, pages):
    did = BLOG_DID.split("/")[2]

    def fetch(collection):
        items = library(did, collection)
        data = {item["uri"]: item for item in items}
        if len(data) != len(items):
            raise click.ClickException("Duplicate Sifa record IDs returned.")
        return data

    return reconcile(list(local_talks()), fetch(PRESENTATION), fetch(DELIVERY), records, pages)


def location_title(local):
    return normal(local["title"]) in normal(local.get("location") or "")


def build_delivery(local, fields, url, old=None):
    """Link an existing delivery or prepare a standalone talk. Never edit shared content."""
    title = local["title"].strip()
    location = (local.get("location") or "").strip()
    if not normal(title):
        raise click.ClickException("Give this talk a title before publishing.")
    if not old and location_title(local):
        click.echo("Warning: the title appears to be a location. Check the talk title before confirming.")
    record = dict(old) if old else {"$type": DELIVERY, "date": local["date"], "title": title}
    if not old:
        if location:
            record["location"] = location
        if fields.get("eventName"):
            record["eventName"] = fields["eventName"]
    for name, limit in (("title", 300), ("eventName", 300), ("location", 256)):
        value = record.get(name, "")
        if len(value) > limit or len(value.encode()) > 10 * limit:
            raise click.ClickException(f"Sifa {name} exceeds its length limit.")
    links = list(record.get("links", []))
    for target, kind in ((url, "Writeup"), (fields.get("link"), "Event")):
        if not target:
            continue
        parsed = urlsplit(target)
        if parsed.scheme not in ("https", "http") or not parsed.netloc:
            raise click.ClickException("Expected a public HTTP(S) talk link.")
        if not any(link["uri"].rstrip("/") == target.rstrip("/") for link in links):
            links.append({"uri": target, "type": "id.sifa.defs#link" + kind})
    if len(links) > 20:
        raise click.ClickException("Sifa deliveries allow at most 20 links.")
    record["links"] = links
    return record


@click.command()
@click.option("--json", "as_json", is_flag=True, help="Include both record URIs and source paths.")
def main(as_json):
    """Compare blog talks with Sifa without signing in or changing records."""
    from publication_state import deployed

    path = ROOT / "data/syndication.json"
    records = json.loads(path.read_text()) if path.exists() else {}
    rows, extras = scan(records, deployed())
    report = list(rows.values()) + [{"state": "Sifa only", "local": None, "deliveries": [e]} for e in extras]
    if as_json:
        click.echo(json.dumps(report, ensure_ascii=False, indent=2))
        return
    for row in report:
        local = row["local"]
        click.echo(f"{row['state']} · {local['path'] if local else '—'}")
        if local:
            click.echo(f"  Blog  {local['date']} · {local['title']}")
        for event in row["deliveries"]:
            click.echo(f"  Sifa  {event['date'] or 'undated'} · {event['title']} · {event['event'] or '—'}")
    click.echo("  ".join(f"{label}: {n}" for label, n in Counter(r["state"] for r in report).items()))


if __name__ == "__main__":
    main()
