"""BookHive inventory and explicit single-event delivery for the private dashboard."""
from contextlib import redirect_stdout
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import click

sys.path.insert(1, str(Path.cwd() / "scripts"))
import atmosphere_preview
import bookhive_check as hive
import publication_state as site
import reading_publish as reading
from standard_restore import DID, sign_in


def state(work, event, records):
    if event.get("status"):
        return "Not finished"
    if records is None:
        return "Unknown"
    result = hive.classify(work, event, records)
    if result == "present":
        return "Matched"
    if result == "review":
        return "Review"
    stamp = event.get("finishedAt") or event.get("posted")
    if not stamp:
        return "Year only"
    try:
        if reading.instant(stamp).year != event["year"]:
            return "Review"
    except (ValueError, click.ClickException):
        return "Needs time"
    return "Not shared"


def inventory():
    catalogue = json.loads(reading.snapshot(reading.CAT))
    events = json.loads(reading.snapshot(reading.EVENTS))
    try:
        records = list(hive.index(hive.library(DID, reading.BOOK)))
    except (click.ClickException, KeyError, ValueError, TypeError):
        records = None
    rows = []
    seen = set()
    for key, event in sorted(events.items(), key=lambda row: row[1]["year"]):
        work = catalogue[event["book"]]
        stamp = event.get("finishedAt") or event.get("posted")
        rows.append(dict(id=key, title=work["title"], author=work.get("author", ""),
                         year=event["year"], date=stamp[:10] if stamp else str(event["year"]),
                         reread=event["book"] in seen, rating=event.get("rating"),
                         post=event.get("post"), state=state(work, event, records)))
        if not event.get("status"):
            seen.add(event["book"])
    rows.sort(key=lambda r: r["date"], reverse=True)
    return dict(rows=rows, checked=datetime.now(timezone.utc).isoformat(), available=records is not None)


def candidates(work):
    import requests
    response = requests.get("https://bookhive.buzz/xrpc/buzz.bookhive.searchBooks",
                            params={"q": work["title"], "limit": 10}, timeout=10)
    response.raise_for_status()
    return [dict(id=b["id"], title=b["title"], author=b["authors"]) for b in response.json()["books"]]


def delivery(req):
    key = req["event"]
    items, files = atmosphere_preview.select_items(event_id=key, publishing=True)
    if len(items) != 1 or items[0].event_id != key:
        raise click.ClickException("Choose one finished reading event.")
    item = items[0]
    work, event = item.reading
    reading.clean_targets(files)
    if site.check_item(item, files, site.deployed()) != "Live":
        raise click.ClickException("The current journal entry and any linked note must be live first.")
    records = hive.library(DID, reading.BOOK)
    if state(work, event, list(hive.index(records))) != "Not shared":
        raise click.ClickException("Refresh Books. This read is already present or needs review.")
    hive_id = work.get("hiveId")
    if not hive_id:
        choices = candidates(work)
        if not req.get("hive"):
            return {"choices": choices}
        if req["hive"] not in {c["id"] for c in choices}:
            raise click.ClickException("The selected edition changed. Preview again.")
        hive_id = req["hive"]
    matches = [reading.RemoteRecord(r["uri"], r["cid"], r["value"]) for r in records
               if r["value"].get("hiveId") == hive_id or r["uri"] == work.get("bookHiveUri")]
    old = matches[0] if matches else None
    if len(matches) > 1 or (old and old.value.get("hiveId") != hive_id) or (
            work.get("bookHiveUri") and (not old or work["bookHiveUri"] != old.uri)):
        raise click.ClickException("The saved BookHive identity needs review.")
    if old and (old.value.get("finishedAt") and reading.instant(old.value["finishedAt"]).year >= event["year"]
                or any(reading.instant(r["finishedAt"]).year == event["year"]
                       for r in old.value.get("previousReads", []) if r.get("finishedAt"))):
        raise click.ClickException("A completion already exists for this year or a later one.")
    record = reading.book_record(old, work, event, hive_id, "", preview_history=True)
    # New records receive a creation timestamp at write time. Bind all other
    # fields, the indexed sources and the remote revision to the preview.
    token = reading.fingerprint([key, files, old, {k:v for k,v in record.items() if k != "createdAt"}])
    if req.get("confirm") is not True:
        return dict(token=token, title=work["title"], author=work["author"], hive=hive_id,
                    finished=record["finishedAt"], previous=old and old.value.get("finishedAt"),
                    rating=event.get("rating"), updating=bool(old))
    if token != req.get("token"):
        raise click.ClickException("The preview changed. Check the new preview before sharing.")
    agent = sign_in()
    if agent.me.did != DID:
        raise click.ClickException("Unexpected account.")
    reading.clean_targets(files)
    actual = reading.find_record(agent, reading.BOOK, "hiveId", hive_id)
    if actual != old:
        raise click.ClickException("BookHive changed. Preview again.")
    uri = reading.write_record(agent, reading.BOOK, old, record, work.get("bookHiveUri"), None)
    found = reading.find_record(agent, reading.BOOK, "hiveId", hive_id)
    if not found or found.uri != uri or found.value != record:
        raise click.ClickException("Delivery unverified. Refresh Books before retrying.")
    catalogue, events = (json.loads(files[p]) for p in (reading.CAT, reading.EVENTS))
    catalogue[event["book"]].update(hiveId=hive_id, bookHiveUri=uri)
    events[key]["bookHiveHash"] = reading.fingerprint(record)
    reading.stage_metadata(files, {reading.CAT: reading.records_json(catalogue),
                                   reading.EVENTS: reading.records_json(events)})
    return {"saved": True}


if __name__ == "__main__":
    try:
        with redirect_stdout(sys.stderr):
            result = inventory() if sys.argv[1] == "inventory" else delivery(json.load(sys.stdin))
    except click.ClickException as exc:
        result = {"error": exc.format_message()}
    except Exception as exc:
        result = {"error": f"BookHive check failed ({type(exc).__name__}). Refresh before retrying."}
    print(json.dumps(result))
