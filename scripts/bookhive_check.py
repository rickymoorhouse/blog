"""Compare the reading journal with public AT Protocol records, without credentials."""
import json
import re
import unicodedata
from datetime import datetime
from urllib.parse import urlencode
from urllib.request import urlopen

import click

from add_book import normalize_isbn


def fetch(url):
    with urlopen(url, timeout=20) as response:
        return json.load(response)


def repository_server(did):
    doc = fetch(f"https://plc.directory/{did}")
    server = next(s["serviceEndpoint"] for s in doc["service"] if s["id"].endswith("#atproto_pds"))
    if not server.startswith("https://") or doc["id"] != did:
        raise ValueError("unexpected identity document")
    return server.rstrip("/")


def library(did, collection):
    try:
        server = repository_server(did)
        params = {"repo": did, "collection": collection, "limit": 100}
        records, seen = [], set()
        while True:
            page = fetch(f"{server}/xrpc/com.atproto.repo.listRecords?{urlencode(params)}")
            for item in page["records"]:
                if not item["uri"].startswith(f"at://{did}/{collection}/"):
                    raise ValueError("unexpected repository")
                records.append(item)
            cursor = page.get("cursor")
            if not cursor:
                return records
            if cursor in seen:
                raise ValueError("repeated pagination cursor")
            seen.add(cursor)
            params["cursor"] = cursor
    except (OSError, ValueError, KeyError, TypeError, StopIteration) as exc:
        if collection.startswith("social.grain."):
            raise click.ClickException(f"Could not read the full Grain collection {collection} ({exc}).") from exc
        if collection.startswith("id.sifa."):
            raise click.ClickException(f"Could not read the full Sifa collection {collection} ({exc}).") from exc
        if collection in ("site.standard.document", "app.bsky.feed.post"):
            name = "Standard.site" if collection == "site.standard.document" else "Bluesky"
            raise click.ClickException(f"Could not verify the full {name} collection ({exc}).") from exc
        raise click.ClickException(f"Could not verify the full BookHive library ({exc}). "
                                   "Retry or use --pending --offline for local receipts only.") from exc


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum())


def title(text):
    return normalized(re.split(r"[:(]", text, maxsplit=1)[0])


def authors(text):
    return {normalized(a) for a in re.split(r"\t|, | & | and ", text) if a.strip()}


def isbns(values):
    return {isbn for value in values if (isbn := normalize_isbn(value))}


def index(records):
    for item in records:
        data = item["value"]
        ids = data.get("identifiers") or {}
        dates = [r.get("finishedAt") for r in data.get("previousReads", [])]
        dates.append(data.get("finishedAt"))
        dates_read = set()
        for stamp in filter(None, dates):
            dates_read.add(datetime.fromisoformat(stamp).date())
        yield (item["uri"], data.get("hiveId") or ids.get("hiveId"),
               isbns([ids.get("isbn13"), ids.get("isbn10")]), title(data["title"]),
               authors(data["authors"]), dates_read, data.get("status"), data.get("finishedAt"))


def classify(work, event, records):
    local = isbns([work.get("isbn13"), event.get("isbn13"), *work.get("reportedISBNs", [])])
    name, credits = title(work["title"]), authors(work.get("author", ""))
    uncertain = False
    stamp = event.get("finishedAt") or event.get("posted") or ""
    for uri, hive, ids, other, writers, dates, status, finished in records:
        years = {date.year for date in dates}
        same_id = uri == work.get("bookHiveUri") or (hive and hive == work.get("hiveId"))
        same_name = name and name == other
        if same_id or local & ids or (same_name and credits & writers):
            if event["year"] in years:
                return "present"
            if any(year > event["year"] for year in years):
                uncertain = True
            if not finished and (not status or status.endswith("#finished")):
                uncertain = True
        elif (credits & writers and other in (name + "omnibus", name + "omnibusedition")
              and any(date.isoformat() == stamp[:10] for date in dates)):
            return "present"
        elif same_name or (credits & writers and name and other and (name in other or other in name)):
            uncertain = True
    if uncertain or event.get("bookHiveHash"):
        return "review"
    return "missing"
