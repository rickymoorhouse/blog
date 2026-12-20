"""Plan and deliver one live post, keeping receipts outside authored content."""
from base64 import b32encode
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import urlsplit

import click

import atmosphere
import bluesky_publish as sky
from bookhive_check import library
import publication_state as site
import talks
from reading_publish import DOCUMENT, clean_targets
from standard_inventory import route
from standard_restore import DID, prepare, record_key, sign_in

COLLECTIONS = {"standard-site": DOCUMENT, "bluesky": sky.COLLECTION, "sifa": talks.DELIVERY}


@dataclass
class Plan:
    collection: str
    uri: str | None
    old: dict | None
    record: dict
    cover: bytes | None = None

    @property
    def action(self):
        if self.old is None:
            return "Restore" if self.uri else "Create"
        return "Skip" if self.old["value"] == self.record else "Update"

    @property
    def prefix(self):
        return f"at://{DID}/{self.collection}/"


def public_records(collection):
    result = {}
    for row in library(DID, collection):
        uri, value = row["uri"], row["value"]
        record_key(uri, f"at://{DID}/{collection}/")
        if uri in result or not row.get("cid") or not isinstance(value, dict):
            raise click.ClickException("Ambiguous or incomplete public records.")
        if collection == DOCUMENT and value.get("site") != atmosphere.BLOG_DID:
            raise click.ClickException("Unexpected Standard.site publication.")
        result[uri] = row
    return result


def links_to(record, collection, path):
    if collection == DOCUMENT:
        links = [record.get("canonicalUrl"), record.get("path")]
    else:
        links = [feature.get("uri") for facet in record.get("facets", [])
                 for feature in facet.get("features", [])]
        links.extend(re.findall(r'https?://[^\s]+', record.get("text", "")))
        links.append(record.get("embed", {}).get("external", {}).get("uri"))
    return any(route(link) == route(path) for link in links
               if link and (collection == DOCUMENT or urlsplit(link).hostname == urlsplit(site.SITE).hostname))


def resolve(key, destination, fields, records, path, remote):
    collection = COLLECTIONS[destination]
    prefix = f"at://{DID}/{collection}/"
    legacy = fields.get("atUri" if collection == DOCUMENT else "blueskyUri")
    if collection == sky.COLLECTION and not legacy and fields.get("bsky"):
        legacy = prefix + str(fields["bsky"])
    owners = {name: row.get("destinations", {}).get(destination, {}).get("uri")
              for name, row in records.items()}
    uri = owners.get(key) or legacy
    if uri:
        record_key(uri, prefix)
        if legacy and legacy != uri:
            raise click.ClickException("Map and front matter disagree. Check the record IDs.")
    matches = {u for u, row in remote.items() if links_to(row["value"], collection, path)}
    if len(matches) > 1 or (uri and matches and uri not in matches):
        raise click.ClickException("Conflicting destination records for this URL. Review them first.")
    if not uri and matches and collection == sky.COLLECTION:
        # A casual link in a conversation does not authorise replacing that post.
        found = remote[next(iter(matches))]["value"]
        if not found.get("text", "").strip().endswith(site.SITE + path):
            raise click.ClickException("Unmapped Bluesky reference. Check the map before publishing.")
    uri = uri or next(iter(matches), None)
    if uri and any(k != key and other == uri for k, other in owners.items()):
        raise click.ClickException("Another source owns this record.")
    return uri


def cover_blob(data):
    # AT Protocol blobs use CIDv1 with raw bytes and a SHA-256 multihash.
    cid = b32encode(b"\x01\x55\x12\x20" + sha256(data).digest()).decode().lower().rstrip("=")
    return {"$type": "blob", "ref": {"$link": "b" + cid}, "mimeType": "image/jpeg", "size": len(data)}


def standard_plan(key, uri, entry, text, fields, remote):
    candidate = prepare(key, uri, entry, text, fields)
    old = remote.get(uri)
    title = candidate.record["title"].strip().casefold()
    if not old and any((row["value"].get("title") or "").strip().casefold() == title for row in remote.values()):
        raise click.ClickException("A document with the same title already exists. Review its URL.")
    previous = old["value"] if old else {}
    if old and not links_to(previous, DOCUMENT, entry["url"]) and previous.get("title") != candidate.record["title"]:
        raise click.ClickException("Both the mapped document title and URL differ. Check the map.")
    record = {**previous, **candidate.record}
    for name in ("description", "tags"):
        if name not in candidate.record:
            record.pop(name, None)
    if candidate.cover:
        record["cover"] = cover_blob(candidate.cover)
    elif "featured" in fields and not fields["featured"]:
        record.pop("cover", None)
    return Plan(DOCUMENT, uri, old, record, candidate.cover)


def bluesky_plan(key, uri, entry, text, fields, remote):
    if site.verify(entry) != "Live":
        raise click.ClickException("The live post could not be verified.")
    url = site.SITE + entry["url"]
    body = text.partition("\n---\n")[2].strip()
    copy = fields.get("social")
    if not copy:
        copy = body if key.startswith("microblog/") else fields.get("summary") or fields.get("title")
    if not isinstance(copy, str) or not copy.strip():
        raise click.ClickException("Provide social copy, a title or a summary.")
    old = remote.get(uri)
    previous = old["value"] if old else {}
    if old and not links_to(previous, sky.COLLECTION, entry["url"]):
        raise click.ClickException("The mapped Bluesky post does not link to this page.")
    if "reply" in previous or "embed" in previous:
        raise click.ClickException("Cannot replace a Bluesky reply or a post with embedded content.")
    payload = sky.compose(copy.strip(), url)
    record = {**previous, "$type": sky.COLLECTION, **payload}
    return Plan(sky.COLLECTION, uri, old, record)


def sifa_plan(key, entry, fields, records, pages, remote):
    if site.verify(entry) != "Live":
        raise click.ClickException("The live talk could not be verified.")
    presentations = public_records(talks.PRESENTATION)
    rows, _ = talks.reconcile(list(talks.local_talks()), presentations, remote, records, pages)
    row = rows.get(key)
    if not row or row["state"] not in ("Matched", "Local only"):
        raise click.ClickException("Sifa match needs review. Compare dates, titles and IDs with scripts/talks.py.")
    uri = row["deliveries"][0]["uri"] if row["deliveries"] else None
    old = remote.get(uri)
    record = talks.build_delivery(row["local"], fields, site.SITE + entry["url"], old and old["value"])
    return Plan(talks.DELIVERY, uri, old, record)


def plan(key, destination, records):
    if destination == "sifa" and not key.startswith("talks/"):
        raise click.ClickException("Only talks can be published to Sifa.")
    if destination == "standard-site" and not site.supports_standard_site(key):
        kind = "Talks" if key.startswith("talks/") else "Microblogs"
        raise click.ClickException(f"{kind} cannot be published to Standard.site. Use --to bluesky.")
    path = "content/" + key
    text = Path(path).read_text()
    clean_targets({path: text})
    pages = site.deployed()
    state = site.state(key, text, pages)
    if state != "Live":
        raise click.ClickException(f"Website {state}. Only verified live posts can be syndicated.")
    entry = pages[site.digest(key)]
    fields, _ = site.source(text)
    remote = public_records(COLLECTIONS[destination])
    if destination == "sifa":
        return sifa_plan(key, entry, fields, records, pages, remote)
    uri = resolve(key, destination, fields, records, entry["url"], remote)
    if destination == "standard-site":
        return standard_plan(key, uri, entry, text, fields, remote)
    proposal = bluesky_plan(key, uri, entry, text, fields, remote)
    if proposal.action == "Update" and not (fields.get("blueskyUri") or fields.get("bsky")
            or records.get(key, {}).get("destinations", {}).get(destination, {}).get("uri")):
        raise click.ClickException("A different Bluesky post links here. Check the map before replacing it.")
    return proposal


def deliver(repo, proposal):
    record = dict(proposal.record)
    if proposal.collection in (sky.COLLECTION, talks.DELIVERY) and not proposal.old:
        record["createdAt"] = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    params = {"repo": DID, "collection": proposal.collection}
    if proposal.uri:
        params["rkey"] = record_key(proposal.uri, proposal.prefix)
    try:
        outgoing = dict(record)
        if proposal.cover and (not proposal.old or proposal.old["value"].get("cover") != record["cover"]):
            outgoing["cover"] = repo.upload_blob(proposal.cover).blob
        params["record"] = outgoing
        if proposal.old:
            params["swap_record"] = proposal.old["cid"]
            result = repo.put_record(params)
        else:
            result = repo.create_record(params)
    except Exception as error:
        raise click.ClickException(f"Delivery unconfirmed ({type(error).__name__}). Run --preview before retrying.") from error
    uri = result.uri
    record_key(uri, proposal.prefix)
    if proposal.uri and uri != proposal.uri:
        raise click.ClickException("Unexpected record ID after delivery.")
    found = public_records(proposal.collection).get(uri)
    if not found or found["value"] != record:
        raise click.ClickException("Read-back differs from the expected record. Check --preview before retrying.")
    return uri


def run(key, destination, preview, records):
    proposal = plan(key, destination, records)
    click.echo(f"{proposal.action} · {destination} · {key}")
    if proposal.uri:
        click.echo(proposal.uri)
    if proposal.collection == DOCUMENT:
        click.echo(f"{proposal.record['title']} · {proposal.record['canonicalUrl']}")
    elif proposal.collection == talks.DELIVERY:
        import json
        click.echo(json.dumps(proposal.record, indent=2, ensure_ascii=False))
    elif not sky.show(proposal.record):
        raise click.ClickException("Shorten the social copy before publishing.")
    if proposal.action == "Update":
        old = proposal.old["value"]
        changed = sorted(k for k in old.keys() | proposal.record.keys() if old.get(k) != proposal.record.get(k))
        click.echo("Changed fields: " + ", ".join(changed))
        if proposal.collection == sky.COLLECTION:
            click.echo(f"Previous Bluesky text: {old['text']}")
    if preview:
        return None
    uri = proposal.uri
    if proposal.action != "Skip":
        if not click.confirm(f"{proposal.action} this public record on {destination}?", default=False):
            return None
        agent = sign_in()
        if agent.me.did != DID:
            raise click.ClickException("Signed-in account differs from the publication owner.")
        if plan(key, destination, records) != proposal:
            raise click.ClickException("The proposed delivery changed. Preview again.")
        uri = deliver(agent.com.atproto.repo, proposal)
        click.echo(f"Verified {uri}")
    if proposal.collection == talks.DELIVERY:
        return talks.receipt({"uri": uri, "presentationUri": proposal.record.get("presentationRef", {}).get("uri")})
    receipt = dict(records.get(key, {}).get("destinations", {}).get(destination, {}), uri=uri)
    if proposal.collection == sky.COLLECTION:
        receipt["url"] = f"https://bsky.app/profile/{DID}/post/{record_key(uri, proposal.prefix)}"
    return receipt
