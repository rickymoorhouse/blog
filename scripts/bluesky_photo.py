"""Create one Bluesky post with the page collage or featured JPEG."""
from base64 import b64encode
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
from io import BytesIO
import json
from pathlib import Path

import click
from PIL import Image

import bluesky_publish as sky
from photo_delivery import Photo, collage_image, export, tid, verify_sources
import photo_picker
import post_publish as post
import publication_state as pub


def same_record(actual, expected):
    """The SDK may add lexicon types to nested objects during upload."""
    from copy import deepcopy
    record = deepcopy(actual)
    if not isinstance(record, dict):
        return False

    def optional_type(item, name):
        if item.get("$type") == name:
            del item["$type"]

    try:
        for facet in record.get("facets", []):
            optional_type(facet, "app.bsky.richtext.facet")
            optional_type(facet["index"], "app.bsky.richtext.facet#byteSlice")
        for image in record.get("embed", {}).get("images", []):
            optional_type(image, "app.bsky.embed.images#image")
            optional_type(image.get("aspectRatio", {}), "app.bsky.embed.defs#aspectRatio")
    except (AttributeError, KeyError, TypeError):
        return False
    return record == expected


def pending_path(key):
    return pub.ROOT / ".preview" / "bluesky" / (pub.digest(key) + ".pending.json")


def plan(key, alt, records, remote):
    path = pub.ROOT / "content" / key
    text = path.read_text()
    fields = {k.lower(): v for k, v in pub.source(text)[0].items()}
    files = pub.photo_files(path)
    pages = pub.deployed()
    if pub.state(key, text, pages, files=files) != "Live":
        raise ValueError("Verify that the photo page and its originals are live first.")
    entry = pages[pub.digest(key)]
    if fields.get("collage"):
        name, data = collage_image(entry)
        source_hash = sha256(data).hexdigest()
    else:
        name = fields.get("featured")
        if not isinstance(name, str) or name not in files or Path(name).suffix.lower() not in (".jpg", ".jpeg"):
            raise ValueError("Set featured to a JPEG filename in this bundle.")
        if (path.parent / name).is_symlink():
            raise ValueError("Choose a bundle original.")
        data = export(path.parent / name, max_bytes=2_000_000)
        source_hash = files[name]
    fields["blueskyUri"] = fields.get("blueskyuri")
    uri = post.resolve(key, "bluesky", fields, records, entry["url"], remote)
    saved = records.get(key, {}).get("destinations", {}).get("bluesky", {})
    if uri and (uri != saved.get("uri") or uri not in remote):
        raise ValueError("Review the existing Bluesky reference before publishing.")
    record = post.bluesky_plan(key, None, entry, text, fields, {}).record
    caption = next((i.get("alt") for i in fields.get("images") or []
                    if isinstance(i, dict) and i.get("src") == name), "")
    if not caption and saved.get("sourceHash") == source_hash:
        caption = saved.get("alt")
    caption = str(alt[0] if alt else caption or "").strip()
    photo = Photo(name, source_hash, data, caption)
    with Image.open(BytesIO(data)) as image:
        width, height = image.size
    embed = dict(image=post.cover_blob(data), alt=caption, aspectRatio=dict(width=width, height=height))
    record["embed"] = {"$type": "app.bsky.embed.images", "images": [embed]}
    if uri:
        old = remote[uri]["value"]
        if old != dict(record, createdAt=old.get("createdAt")):
            raise ValueError("Existing Bluesky post differs. Review it before making changes.")
    return photo, record, pub.SITE + entry["url"], saved


def preview(key, photo, record, saved):
    fits = sky.show(record)
    print(f"Featured · {photo.name} · {len(photo.data):,} bytes · Alt · {photo.alt or 'Missing'}")
    name = Path(photo.name).name if photo.name.startswith("/") else photo.name
    local = dict(featured=name, files=[name], receipt=saved,
                 annotations={name: photo.alt}, title="Bluesky")
    if photo.name.startswith("/"):
        local["collage_url"] = pub.SITE + photo.name
    output = pending_path(key).with_name(Path(key).parent.name + ".html")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('<!doctype html><meta charset="utf-8"><title>Bluesky preview</title>'
                      '<style>body{max-width:680px;margin:4% auto;font:16px system-ui;color:#183b38}'
                      'pre{white-space:pre-wrap}img{max-width:100%;max-height:60vh}</style>'
                      f'<h1>Bluesky preview</h1><pre>{escape(record["text"])}</pre>'
                      f'<img alt="{escape(photo.alt)}" src="data:image/jpeg;base64,{b64encode(photo.data).decode()}">'
                      f'<p>{escape(photo.name)} · Alt · {escape(photo.alt or "Missing")}</p>'
                      + photo_picker.picker(key, local, bluesky=True) + photo_picker.ASSETS)
    print(output)
    return fits


def run(key, images, alt, dry_run, records, load):
    if images or len(alt or []) > 1:
        raise ValueError("Bluesky uses the collage or featured image and accepts one --alt.")
    pending = pending_path(key)
    previous = json.loads(pending.read_text()) if pending.exists() else None
    remote = post.public_records(sky.COLLECTION)
    if previous and not dry_run:
        receipt = previous["receipt"]
        found = remote.get(receipt["uri"])
        if found:
            saved = records.get(key, {}).get("destinations", {}).get("bluesky")
            if not same_record(found["value"], previous["record"]) or (saved and saved != receipt):
                raise ValueError("Pending Bluesky delivery differs. Review before retrying.")
            print("Recovered verified Bluesky delivery")
            return receipt
    proposal = plan(key, alt, records, remote)
    photo, record, canonical, saved = proposal
    fits = preview(key, photo, record, saved)
    if saved:
        print("Skip · already shared on Bluesky")
        return None
    if dry_run:
        return None
    if not fits or not photo.alt:
        raise ValueError("Provide alt text and keep the Bluesky copy within the displayed limits.")
    rkey = previous["rkey"] if previous else tid()
    stamp = previous["record"]["createdAt"] if previous else datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    uri = f"at://{post.DID}/{sky.COLLECTION}/{rkey}"
    receipt = dict(uri=uri, url=f"https://bsky.app/profile/{post.DID}/post/{rkey}",
                   source=photo.name, sourceHash=photo.source_hash, alt=photo.alt,
                   blobCid=record["embed"]["images"][0]["image"]["ref"]["$link"])
    attempt = dict(rkey=rkey, receipt=receipt, record=dict(record, createdAt=stamp))
    if previous and previous != attempt:
        raise ValueError("Pending Bluesky attempt differs. Review before retrying.")
    if not click.confirm(f"Post {photo.name} publicly on Bluesky?", default=False):
        return None
    agent = post.sign_in()
    if agent.me.did != post.DID:
        raise ValueError("Unexpected Bluesky account")
    if (load() != records or plan(key, alt, records, post.public_records(sky.COLLECTION)) != proposal
            or (not photo.name.startswith("/") and verify_sources(key, [photo]) != canonical)):
        raise ValueError("Publication changed. Preview again.")
    if not previous:
        with pending.open("x") as file:
            json.dump(attempt, file)
    repo = agent.com.atproto.repo
    try:
        blob = repo.upload_blob(photo.data).blob.to_json_representation()
        if blob.model_dump(by_alias=True) != post.cover_blob(photo.data):
            raise ValueError("Unexpected uploaded image")
        result = repo.create_record(dict(repo=post.DID, collection=sky.COLLECTION,
                                         rkey=rkey, record=attempt["record"]))
        if result.uri != uri or not same_record(
                post.public_records(sky.COLLECTION).get(uri, {}).get("value"), attempt["record"]):
            raise ValueError("Bluesky read-back failed")
    except Exception as error:
        raise click.ClickException("Bluesky delivery unconfirmed. Retry the same command to verify.") from error
    return receipt
