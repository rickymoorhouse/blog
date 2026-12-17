"""Publish reading entries from the Git index, keeping the journal authoritative."""
import datetime
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import NamedTuple

import click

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


def find_record(agent, collection, field, value):
    params = {"repo": agent.me.did, "collection": collection, "limit": 100}
    matches = []
    while True:
        page = agent.com.atproto.repo.list_records(params)
        for item in page.records:
            # The SDK wraps custom lexicons in DotDict, where .get resolves to None.
            data = item.value if isinstance(item.value, dict) else item.value.to_dict()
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


def book_record(old, work, event, hive_id, review):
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
    correcting = old and event.get("bookHiveHash") == fingerprint(old.value)
    if previous and instant(previous) != finished and not correcting:
        if instant(previous) > finished:
            raise click.ClickException("BookHive has a newer completion. Skipping this older event.")
        prior = list(record.get("previousReads", []))
        if not any(instant(item["finishedAt"]) == instant(previous) for item in prior):
            if len(prior) >= 50:
                raise click.ClickException("BookHive history is full. No records changed.")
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


def publish_document(agent, publication, strip, work, event, text):
    url = SITE + event["post"]
    body = text.split("\n---\n", 1)[1].strip()
    old = find_record(agent, DOCUMENT, "canonicalUrl", url)
    record = dict(old.value) if old else {}
    record.update({
        "$type": DOCUMENT, "site": publication, "canonicalUrl": url,
        "path": event["post"], "title": "Finished reading: " + work["title"],
        "publishedAt": event["posted"], "textContent": strip(body),
        "content": {"$type": "at.markpub.markdown",
                    "text": {"$type": "at.markpub.text", "markdown": body}},
    })
    header = text.split("\n---\n", 1)[0]
    existing = re.search(r"^atUri: (\S+)", header, re.M)
    uri = write_record(agent, DOCUMENT, old, record, existing[1] if existing else None,
                       event.get("documentHash"))
    event["documentHash"] = fingerprint(record)
    return text if existing else text.replace("---\n", f"---\natUri: {uri}\n", 1)


def check_sources(work, event, files):
    note = None
    for ref in event["sources"]:
        if ref.split("/yearRead/")[0] not in work["sources"]:
            raise click.ClickException(f"Stage the catalogue source for {ref}.")
        if ref.startswith("content/microblog/"):
            if note or ".." in Path(ref).parts or not ref.endswith(".md"):
                raise click.ClickException(f"Expected one Markdown note. Check {ref}.")
            note = ref
            files[ref] = snapshot(ref)
        elif match := re.fullmatch(r"(\d{4}\.md):(\d+)", ref):
            if len(snapshot("content/reading/" + match[1]).splitlines()) < int(match[2]):
                raise click.ClickException(f"Stage the annual log for {ref}.")
        elif match := re.fullmatch(r"books.json#(\d+)/yearRead/(\d+)", ref):
            rows = json.loads(snapshot("data/books.json"))["books"]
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


def staged_reading(changed, event_id, preview, publication, strip, login):
    """Return False only when the staged selection is unrelated to reading."""
    reading = any(p in (CAT, EVENTS) or p.startswith("content/reading/") for p in changed)
    if not (reading or event_id or any(p.startswith("content/microblog/") for p in changed)):
        return False
    files = {path: snapshot(path) for path in (CAT, EVENTS)}
    catalogue, events = (json.loads(files[p]) for p in (CAT, EVENTS))
    if event_id and event_id not in events:
        raise click.ClickException(f"Unknown staged reading event {event_id}")
    before = json.loads(snapshot(EVENTS, "HEAD")) if EVENTS in changed else events
    corrected = set()
    if CAT in changed and not event_id:
        prior_catalogue = json.loads(snapshot(CAT, "HEAD"))
        for book, work in catalogue.items():
            prior = prior_catalogue.get(book, {})
            if prior and any(work.get(field) != prior.get(field) for field in ("title", "author")):
                candidates = [(e["year"], key) for key, e in events.items()
                              if e["book"] == book and not e.get("status")]
                if candidates:
                    corrected.add(max(candidates)[1])
    selected = []
    for key, event in events.items():
        if event_id:
            if key != event_id:
                continue
        elif key not in corrected and before.get(key) == event and not changed.intersection(event["sources"]):
            continue
        if event.get("status"):
            click.echo(f"Skipping {key} ({event['status']}).")
            continue
        work = catalogue.get(event["book"])
        if not work:
            raise click.ClickException(f"Stage the catalogue entry for {event['book']}.")
        note = check_sources(work, event, files)
        selected.append((key, work, event, note))
    if not event_id:
        linked = {ref for event in events.values() for ref in event["sources"]}
        for path in changed - linked:
            if path.startswith("content/microblog/") and path.endswith(".md") and re.search(
                    r"finished reading|currently reading|started reading|📚|📖|[★⭐]", snapshot(path), re.I):
                raise click.ClickException(f"Stage the catalogue and event linking {path} before publishing.")
    if not selected:
        if reading:
            click.echo("No changed finished reading events. Use --event ID to retry.")
        return reading
    if not preview:
        clean_targets(files)
    agent = None
    for key, work, event, note in selected:
        click.echo(f"{key} · {work['title']} by {work['author']} · finished")
        message = ""
        if note:
            body = files[note].split("\n---\n", 1)[1].strip()
            click.echo(SITE + event["post"] + "\n" + body)
            message = body.partition("\n\n")[2].strip()
        else:
            click.echo(f"{SITE}/reading/{event['year']}/")
        if preview:
            click.echo("Available destinations: BookHive" + (", Standard.site (site.standard.document)" if note else ""))
            continue
        if note and click.confirm("Publish this microblog as a public Standard.site document?"):
            agent = agent or login()
            clean_targets(files)
            text = publish_document(agent, publication, strip, work, event, files[note])
            stage_metadata(files, {note: text, EVENTS: records_json(events)})
            click.echo("Standard.site document up to date.")
        if click.confirm("Syndicate to BookHive now?"):
            agent = agent or login()
            clean_targets(files)
            if publish_book(agent, work, event, message):
                stage_metadata(files, {CAT: records_json(catalogue), EVENTS: records_json(events)})
                click.echo("BookHive up to date.")
    return True
