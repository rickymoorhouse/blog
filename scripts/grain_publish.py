"""Create one Grain gallery atomically and recover unconfirmed attempts."""
from datetime import datetime, timezone
from io import BytesIO
import json
import secrets
import time

import click
from atproto import models
from PIL import Image

import grain
from photo_delivery import verify_source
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


def tid():
    alphabet = "234567abcdefghijklmnopqrstuvwxyz"
    value = (time.time_ns() // 1000 << 10) | secrets.randbits(10)
    return "".join(alphabet[(value >> shift) & 31] for shift in range(60, -1, -5))


def prepare(photo, title, description, canonical, rkey, stamp):
    # A record key is scoped to its collection. Reserve one for the whole set.
    def uri(collection):
        return f"at://{DID}/{collection}/{rkey}"

    with Image.open(BytesIO(photo.data)) as image:
        width, height = image.size
    end = len(description.encode())
    facet = {"index": {"byteStart": end - len(canonical.encode()), "byteEnd": end},
             "features": [{"$type": "app.bsky.richtext.facet#link", "uri": canonical}]}
    blob = cover_blob(photo.data)
    records = {
        GALLERY: dict(title=title, description=description, facets=[facet]),
        PHOTO: dict(photo=blob, alt=photo.alt, aspectRatio=dict(width=width, height=height)),
        ITEM: dict(gallery=uri(GALLERY), item=uri(PHOTO), position=0),
    }
    for collection, value in records.items():
        value.update({"$type": collection, "createdAt": stamp})
    receipt = dict(uri=uri(GALLERY), url=f"https://grain.social/profile/rickymoorhouse.uk/gallery/{rkey}",
                   items=[dict(source=photo.name, sourceHash=photo.source_hash, position=0,
                               photoUri=uri(PHOTO), itemUri=uri(ITEM), blobCid=blob["ref"]["$link"])])
    return dict(records=records, receipt=receipt, rkey=rkey, stamp=stamp)


def verified(attempt):
    found = 0
    for collection, expected in attempt["records"].items():
        uri = f'at://{DID}/{collection}/{attempt["rkey"]}'
        actual = grain.collection(collection.removeprefix("social.grain.")).get(uri)
        if actual is not None:
            if actual != expected:
                raise ValueError("Reserved Grain record differs. Inspect before retrying.")
            found += 1
    if found and found != 3:
        raise ValueError("Incomplete Grain delivery. Check the public records before retrying.")
    return found == 3


def deliver(repo, attempt, data):
    writes = models.ComAtprotoRepoApplyWrites
    batch = [writes.Create(collection=nsid, rkey=attempt["rkey"], value=record)
             for nsid, record in attempt["records"].items()]
    request = writes.Data(repo=DID, writes=batch)
    blob = repo.upload_blob(data).blob.to_json_representation()
    if blob.model_dump(by_alias=True) != attempt["records"][PHOTO]["photo"]:
        raise ValueError("Unexpected uploaded blob")
    repo.apply_writes(request)


def run(key, images, alt, dry_run, records, load):
    pending = pending_path(key)
    previous = json.loads(pending.read_text()) if pending.exists() else None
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
    if action != "Create gallery" or notes or len(photos) != 1:
        raise ValueError("Only a new gallery with one live, captioned image can be published. Check the preview.")
    photo = photos[0]
    rkey = previous["rkey"] if previous else tid()
    stamp = previous["stamp"] if previous else datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    attempt = prepare(photo, title, description, canonical, rkey, stamp)
    if previous and previous != attempt:
        raise ValueError("Pending Grain attempt differs. Review it before trying a different selection.")
    if not click.confirm(f"Upload {photo.name} publicly to Grain as @rickymoorhouse.uk and create this gallery?", default=False):
        return None
    agent = sign_in()
    if agent.me.did != DID:
        raise ValueError("Signed-in account differs from the publication owner")
    if (load() != records or preview(key, images, records, alt) != proposal
            or verify_source(key, photo) != canonical):
        raise ValueError("Publication changed. Preview again.")
    if not previous:
        with pending.open("x") as file:
            json.dump(attempt, file)
    try:
        deliver(agent.com.atproto.repo, attempt, photo.data)
        if verified(attempt):
            return attempt["receipt"]
    except Exception as error:
        raise click.ClickException(f"Grain delivery unconfirmed ({type(error).__name__}). Retry the same command to check the reserved records.") from error
    raise ValueError("Grain delivery not visible yet. Retry the same command to verify.")
