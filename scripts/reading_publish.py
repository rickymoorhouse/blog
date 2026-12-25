"""Publish reading entries from the Git index, keeping the journal authoritative."""
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urljoin

import click
import yaml

import publication_state
from add_book import records_json, save_files

CAT = "data/reading/catalogue.json"
EVENTS = "data/reading/events.json"
BOOK = "buzz.bookhive.book"
DOCUMENT = "site.standard.document"
FINISHED = "buzz.bookhive.defs#finished"
SITE = "https://rickymoorhouse.uk"


def git(*args):
    return subprocess.check_output(["git", *args], text=True)


def snapshot(path, revision=""):
    try:
        return git("show", f"{revision}:{path}")
    except subprocess.CalledProcessError as exc:
        raise click.ClickException(f"Missing {path} in {revision or 'the index'}. Stage the reading files together.") from exc


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def clean_targets(paths):
    for path, original in paths.items():
        if snapshot(path) != original or Path(path).read_text() != original:
            raise click.ClickException(f"{path} changed or has unstaged edits. Resolve them before publishing.")


def stage_metadata(files, changes):
    updates = {name: text for name, text in changes.items() if files[name] != text}
    if not updates:
        return
    clean_targets({name: files[name] for name in updates})
    save_files({Path(name): text for name, text in updates.items()})
    git("add", "--", *updates)
    files.update(updates)


class RemoteRecord(NamedTuple):
    uri: str
    cid: str
    value: dict


def record_value(value):
    """Keep wire field names for typed SDK records and unwrap custom lexicons."""
    if isinstance(value, dict):
        return value
    if callable(getattr(value, "model_dump", None)):
        return value.model_dump(by_alias=True, exclude_none=True)
    return value.to_dict()


def find_record(agent, collection, field, value):
    params = {"repo": agent.me.did, "collection": collection, "limit": 100}
    matches = []
    while True:
        page = agent.com.atproto.repo.list_records(params)
        for item in page.records:
            data = record_value(item.value)
            if data.get(field) == value:
                matches.append(RemoteRecord(item.uri, item.cid, data))
        if not page.cursor:
            break
        params["cursor"] = page.cursor
    if len(matches) > 1:
        raise click.ClickException(f"Multiple {collection} records match {value}. Resolve before publishing.")
    return matches[0] if matches else None


def write_record(agent, collection, old, record, expected_uri, last_hash):
    if expected_uri and (not old or old.uri != expected_uri):
        raise click.ClickException(f"Remote record differs from {expected_uri}. Check the account and record.")
    if old and old.value == record:
        return old.uri
    if old and last_hash and fingerprint(old.value) != last_hash:
        click.confirm("Remote record changed since the last delivery. Apply staged changes anyway?",
                      default=False, abort=True)
    repo = agent.com.atproto.repo
    params = {"repo": agent.me.did, "collection": collection, "record": record}
    if old:
        params.update(rkey=old.uri.rsplit("/", 1)[1], swap_record=old.cid)
        return repo.put_record(params).uri
    return repo.create_record(params).uri


def select_hive(work):
    if work.get("hiveId"):
        return work["hiveId"]
    import requests
    response = requests.get("https://bookhive.buzz/xrpc/buzz.bookhive.searchBooks",
                            params={"q": work["title"], "limit": 10}, timeout=10)
    response.raise_for_status()
    books = response.json()["books"]
    if not books:
        raise click.ClickException("No BookHive matches. Journal preserved.")
    for i, book in enumerate(books, 1):
        click.echo(f"{i}. {book['title']} by {book['authors']}")
    choice = click.prompt("BookHive match (0 skips)", type=click.IntRange(0, len(books)), default=0)
    return books[choice-1]["id"] if choice else None


def instant(value):
    parsed = datetime.datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise click.ClickException(f"Need a finish time with timezone, got {value}.")
    return parsed


def pending_books(include_undated=False, did=None, details=False):
    """Compare indexed reads with the public library or just local receipts."""
    events = json.loads(snapshot(EVENTS))
    catalogue = json.loads(snapshot(CAT))
    from bookhive_check import classify, index, library
    remote = list(index(library(did, BOOK))) if did else None
    dated, incomplete, undated = [], [], []
    counts = {"present": 0, "review": 0}
    for key, event in events.items():
        if event.get("status") or (remote is None and event.get("bookHiveHash")):
            continue
        work = catalogue[event["book"]]
        label = f"{work['title']} · {key}"
        stamp = event.get("finishedAt") or event.get("posted")
        if remote is not None:
            result = classify(work, event, remote)
            if result != "missing":
                counts[result] += 1
                if details and (stamp or include_undated):
                    click.echo(f"{result}  {label}")
                continue
        if not stamp:
            undated.append((event["year"], label))
            continue
        try:
            finished = instant(stamp)
        except (ValueError, click.ClickException):
            incomplete.append(f"{stamp}  {label}")
            continue
        dated.append((finished, f"{stamp[:10]}  {label}"))

    if remote is None:
        click.echo(f"BookHive · {len(dated)} finished reads with timestamps and no local delivery record")
    else:
        click.echo(f"BookHive · {len(remote)} public records · {counts['present']} journal reads matched"
                   f" · {counts['review']} uncertain (use --details --include-undated for all)")
        click.echo(f"{len(dated)} missing reads with finish timestamps")
    for _, label in sorted(dated, reverse=True):
        click.echo(f"  {label}")
    if dated:
        click.echo("Publish one with python3 scripts/atmosphere.py --event EVENT_ID")
    if incomplete:
        click.echo("Needs a finish time with timezone")
        for label in sorted(incomplete, reverse=True):
            click.echo(f"  {label}")
    if undated:
        click.echo(f"{len(undated)} year-only reads need a finish timestamp.")
        if include_undated:
            for year, label in sorted(undated, reverse=True):
                click.echo(f"  {year}  {label}")
        else:
            click.echo("List them with --pending --include-undated.")
    if remote is None:
        click.echo("Checked the Git index only. BookHive may already contain manually added reads.")


def book_record(old, work, event, hive_id, review, *, preview_history=False):
    stamp = event.get("finishedAt") or event.get("posted")
    if not stamp:
        raise click.ClickException("Add a finish timestamp before sharing a year-only entry.")
    finished = instant(stamp)
    record = dict(old.value) if old else {
        "$type": BOOK, "hiveId": hive_id,
        "createdAt": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    previous = record.get("finishedAt")
    if not previous and record.get("startedAt") and instant(record["startedAt"]) > finished:
        raise click.ClickException("A newer read is in progress on BookHive. Skipping the older event.")
    # Earlier reads share the same BookHive record and snapshot as the latest read.
    correcting = (previous and instant(previous).year == finished.year
                  and event.get("bookHiveHash") == fingerprint(old.value))
    if previous and instant(previous) != finished and not correcting:
        if instant(previous) > finished:
            raise click.ClickException("BookHive has a newer completion. Skipping this older event.")
        prior = list(record.get("previousReads", []))
        if not any(instant(item["finishedAt"]) == instant(previous) for item in prior):
            if len(prior) >= 50:
                raise click.ClickException("BookHive history is full. No records changed.")
            if not preview_history:
                click.confirm(f"Move the completion on {previous} to reread history?", abort=True)
            prior.insert(0, {k: record[k] for k in ("startedAt", "finishedAt") if k in record})
        record["previousReads"] = prior
        record.pop("startedAt", None)
    record.update(title=work["title"], authors=work["author"], status=FINISHED, finishedAt=stamp)
    if "rating" in event:
        if event["rating"] not in range(1, 6):
            raise click.ClickException("Use a rating between 1 and 5.")
        record["stars"] = event["rating"] * 2
    if review:
        record["review"] = review
    return record


def publish_book(agent, work, event, message):
    hive_id = select_hive(work)
    if not hive_id:
        return False
    review = message if message and click.confirm("Use the note as a public BookHive review?") else ""
    old = find_record(agent, BOOK, "hiveId", hive_id)
    record = book_record(old, work, event, hive_id, review)
    for field in ("title", "authors", "finishedAt", "stars", "review"):
        if field in record and (not old or old.value.get(field) != record[field]):
            if old and field in old.value:
                click.echo(f"Previous {field}: {old.value[field]}")
            click.echo(f"{field}: {record[field]}")
    if not click.confirm(f"Mark finished on BookHive as {agent.me.handle} and stage metadata?"):
        return False
    uri = write_record(agent, BOOK, old, record, work.get("bookHiveUri"),
                       event.get("bookHiveHash"))
    work.update(hiveId=hive_id, bookHiveUri=uri)
    event["bookHiveHash"] = fingerprint(record)
    return True


def document_record(publication, did, strip, item, old=None):
    """Compose a Standard.site document without accessing the network."""
    url, fields = item.url, item.fields
    record = dict(old.value) if old else {}
    date = fields.get("date")
    if not date:
        raise click.ClickException("A Standard.site document requires a publication date.")
    stamp = datetime.datetime.fromisoformat(str(date))
    if stamp.tzinfo is None:
        stamp = stamp.astimezone()
    body = item.body
    if not item.reading:
        body = re.sub(r"\]\(([^)]+)\)", lambda m: "](" + urljoin(url, m[1]) + ")", body)
    record.update({
        "$type": DOCUMENT, "site": publication, "canonicalUrl": url,
        "path": url.removeprefix(SITE), "title": fields.get("title") or item.body.splitlines()[0],
        "publishedAt": stamp.isoformat(), "textContent": strip(item.body),
        "content": {"$type": "at.markpub.markdown",
                    "text": {"$type": "at.markpub.text", "markdown": body}},
    })
    if not item.reading:
        record["contributor"] = {"did": did, "role": "author", "displayName": "Ricky Moorhouse"}
        for key, field in (("summary", "description"), ("tags", "tags")):
            if fields.get(key):
                record[field] = fields[key]
    if item.reading:
        record["publishedAt"] = item.reading[1]["posted"]
    return record


def indexed_cover(path, name):
    """Resolve an optional cover only within the post's own directory."""
    if Path(name).name != name:
        raise ValueError("expected a local featured image filename")
    matches = [p for p in path.parent.iterdir() if p.name.casefold() == name.casefold()]
    if not matches:
        click.echo(f"Warning: {path.parent / name} is missing. No cover will be uploaded.")
        return None
    if len(matches) != 1:
        raise ValueError(f"cannot resolve featured image {name}")
    image = matches[0]
    data = subprocess.check_output(["git", "show", f":{image}"])
    if data != image.read_bytes():
        raise ValueError(f"unstaged changes to {image}")
    return data


def publish_document(agent, publication, strip, item, text):
    if not publication_state.supports_standard_site(item.path):
        raise click.ClickException("This post is not eligible for Standard.site.")
    url, fields = item.url, item.fields
    header = yaml.safe_load(text.split("\n---\n", 1)[0][4:])
    existing = header.get("atUri")
    old = find_record(agent, DOCUMENT, "canonicalUrl", url)
    if not old and item.kind == "Article":
        old = find_record(agent, DOCUMENT, "canonicalUrl", url.rstrip("/"))
    if not old and existing and item.kind == "Article":
        # A historical ID must be restored at its original key, never replaced.
        import standard_restore
        import syndication

        key = item.path.removeprefix("content/")
        mapped = syndication.load().get(key, {}).get("destinations", {}).get("standard-site", {})
        if mapped.get("uri", existing) != existing or agent.me.did != standard_restore.DID:
            raise click.ClickException("Check the Standard.site account and mapped document ID.")
        pages = publication_state.deployed()
        if publication_state.state(key, text, pages) != "Live":
            raise click.ClickException("Cannot restore a document without a matching live page.")
        candidate = standard_restore.prepare(key, existing, pages[publication_state.digest(key)], text, fields)
        click.echo(f"Restoring {existing}")
        standard_restore.restore_one(agent.com.atproto.repo, candidate)
        return {}
    record = document_record(publication, agent.me.did, strip, item, old)
    if not item.reading and fields.get("featured"):
        blob = indexed_cover(Path(item.path), fields["featured"])
        if blob is not None:
            record["cover"] = agent.com.atproto.repo.upload_blob(blob).blob
    event = item.reading[1] if item.reading else {}
    uri = write_record(agent, DOCUMENT, old, record, existing, event.get("documentHash"))
    changes = {}
    if not existing:
        changes[item.path] = text.replace("---\n", f"---\natUri: {uri}\n", 1)
    if item.reading:
        event["documentHash"] = fingerprint(record)
        events = json.loads(snapshot(EVENTS))
        events[item.event_id] = event
        changes[EVENTS] = records_json(events)
    return changes


def check_sources(work, event, files, read=snapshot):
    note = None
    for ref in event["sources"]:
        if ref.split("/yearRead/")[0] not in work["sources"]:
            raise click.ClickException(f"Stage the catalogue source for {ref}.")
        if ref.startswith("content/microblog/"):
            if note or ".." in Path(ref).parts or not ref.endswith(".md"):
                raise click.ClickException(f"Expected one Markdown note. Check {ref}.")
            note = ref
            files[ref] = read(ref)
        elif match := re.fullmatch(r"(\d{4}\.md):(\d+)", ref):
            if len(read("content/reading/" + match[1]).splitlines()) < int(match[2]):
                raise click.ClickException(f"Stage the annual log for {ref}.")
        elif match := re.fullmatch(r"books.json#(\d+)/yearRead/(\d+)", ref):
            rows = json.loads(read("data/books.json"))["books"]
            try:
                year = rows[int(match[1])-1]["yearRead"][int(match[2])-1]
            except IndexError:
                year = None
            if str(year) != str(event["year"]):
                raise click.ClickException(f"Stage data/books.json for {ref}.")
    if bool(note) != bool(event.get("post")):
        raise click.ClickException("Stage the note path and post together in the event.")
    if note:
        text = files[note]
        if not text.startswith("---\n") or "\n---\n" not in text:
            raise click.ClickException(f"Check front matter in {note}.")
        if not re.fullmatch(r"/microblog/[^/]+/", event["post"]):
            raise click.ClickException(f"Check the microblog route for {note}.")
        date = re.search(r"^date: (\S+)", text, re.M)
        stars = re.search("[★☆]+", text)
        if not date or date[1] != event["posted"] or (stars[0].count("★") if stars else None) != event.get("rating"):
            raise click.ClickException(f"Stage matching date and rating in {EVENTS} for {note}.")
    return note


def corrected_events(events, catalogue, previous):
    """Offer only the latest finished read when the author or title changes."""
    latest = {}
    for key, event in events.items():
        book = event["book"]
        if not event.get("status"):
            latest[book] = max(latest.get(book, (0, "")), (event["year"], key))
    return {key for book, (_, key) in latest.items()
            if book in previous and book in catalogue and any(
                previous[book].get(k) != catalogue[book].get(k) for k in ("title", "author"))}
