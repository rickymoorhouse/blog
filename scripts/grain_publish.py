"""Create one Grain gallery atomically and recover unconfirmed attempts."""
from datetime import datetime, timezone
from io import BytesIO
import json

import click
from atproto import models
from PIL import Image

import grain
from photo_delivery import tid, verify_sources
from photo_preview import preview
from post_publish import cover_blob
import publication_state as pub
from standard_restore import sign_in

DID = grain.BLOG_DID.split("/")[2]
GALLERY = "social.grain.gallery"
PHOTO = "social.grain.photo"
ITEM = "social.grain.gallery.item"


def pending_path(key):
    return pub.ROOT / ".preview" / "grain" / (pub.digest(key) + ".pending.json")


def prepare(photos, title, description, canonical, keys, stamp):
    rkey = keys[0]
    gallery = f"at://{DID}/{GALLERY}/{rkey}"
    end = len(description.encode())
    facet = {"index": {"byteStart": end - len(canonical.encode()), "byteEnd": end},
             "features": [{"$type": "app.bsky.richtext.facet#link", "uri": canonical}]}
    records = {gallery: dict(title=title, description=description, facets=[facet])}
    items = []
    for position, (photo, key) in enumerate(zip(photos, keys, strict=True)):
        with Image.open(BytesIO(photo.data)) as image:
            width, height = image.size
        blob = cover_blob(photo.data)
        photo_uri = f"at://{DID}/{PHOTO}/{key}"
        item_uri = f"at://{DID}/{ITEM}/{key}"
        records[photo_uri] = dict(photo=blob, alt=photo.alt, aspectRatio=dict(width=width, height=height))
        records[item_uri] = dict(gallery=gallery, item=photo_uri, position=position)
        items.append(dict(source=photo.name, sourceHash=photo.source_hash, position=position,
                          photoUri=photo_uri, itemUri=item_uri, blobCid=blob["ref"]["$link"]))
    for uri, value in records.items():
        value.update({"$type": uri.split("/")[-2], "createdAt": stamp})
    receipt = dict(uri=gallery, url=f"https://grain.social/profile/rickymoorhouse.uk/gallery/{rkey}",
                   items=items)
    return dict(records=records, receipt=receipt, keys=keys, stamp=stamp)


def read_pending(path):
    attempt = json.loads(path.read_text())
    if "rkey" in attempt:  # Original single-photo pending format
        key = attempt.pop("rkey")
        attempt["keys"] = [key]
        attempt["records"] = {f"at://{DID}/{nsid}/{key}": value
                              for nsid, value in attempt["records"].items()}
    return attempt


def verified(attempt):
    found = 0
    remote = {nsid: grain.collection(nsid.removeprefix("social.grain."))
              for nsid in (GALLERY, PHOTO, ITEM)}
    for uri, expected in attempt["records"].items():
        actual = remote[expected["$type"]].get(uri)
        if actual is not None:
            if actual != expected:
                raise ValueError("Reserved Grain record differs. Inspect before retrying.")
            found += 1
    if found and found != len(attempt["records"]):
        raise ValueError("Incomplete Grain delivery. Check the public records before retrying.")
    return bool(found)


def deliver(repo, attempt, photos):
    writes = models.ComAtprotoRepoApplyWrites
    batch = [writes.Create(collection=record["$type"], rkey=uri.split("/")[-1], value=record)
             for uri, record in attempt["records"].items()]
    request = writes.Data(repo=DID, writes=batch)
    for photo, item in zip(photos, attempt["receipt"]["items"], strict=True):
        blob = repo.upload_blob(photo.data).blob.to_json_representation()
        if blob.model_dump(by_alias=True) != attempt["records"][item["photoUri"]]["photo"]:
            raise ValueError("Unexpected uploaded blob")
    repo.apply_writes(request)


def run(key, images, alt, dry_run, records, load):
    pending = pending_path(key)
    previous = read_pending(pending) if pending.exists() else None
    if previous and not dry_run and verified(previous):
        current = records.get(key, {}).get("destinations", {}).get("grain")
        if current and current != previous["receipt"]:
            raise ValueError("Conflicting Grain receipt")
        print("Recovered verified Grain delivery")
        return previous["receipt"]
    proposal = preview(key, images, records, alt)
    action, notes, photos, title, description, canonical = proposal
    if dry_run or action.startswith("Skip"):
        return None
    if action != "Create gallery" or notes or not photos or len({p.name for p in photos}) != len(photos):
        raise ValueError("Only a new gallery with live, distinct, captioned images can be published. Check the preview.")
    keys = previous["keys"] if previous else [tid() for _ in photos]
    if len(keys) != len(photos) or len(set(keys)) != len(keys):
        raise ValueError("Check pending Grain selection and reserved keys")
    stamp = previous["stamp"] if previous else datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    attempt = prepare(photos, title, description, canonical, keys, stamp)
    if previous and previous != attempt:
        raise ValueError("Pending Grain attempt differs. Review it before trying a different selection.")
    prompt = f"Create a public Grain gallery with {len(photos)} selected image(s) as @rickymoorhouse.uk?"
    if not click.confirm(prompt, default=False):
        return None
    agent = sign_in()
    if agent.me.did != DID:
        raise ValueError("Signed-in account differs from the publication owner")
    if (load() != records or preview(key, images, records, alt) != proposal
            or verify_sources(key, photos) != canonical):
        raise ValueError("Publication changed. Preview again.")
    if not previous:
        with pending.open("x") as file:
            json.dump(attempt, file)
    try:
        deliver(agent.com.atproto.repo, attempt, photos)
        if verified(attempt):
            return attempt["receipt"]
    except Exception as error:
        raise click.ClickException(f"Grain delivery unconfirmed ({type(error).__name__}). Retry the same command to check the reserved records.") from error
    raise ValueError("Grain delivery not visible yet. Retry the same command to verify.")
