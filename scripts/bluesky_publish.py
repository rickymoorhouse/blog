"""Compose and deliver a single confirmed Bluesky post from an indexed blog post."""
import datetime
import json
import re
from pathlib import Path
from urllib.parse import urljoin

import click
import regex
import yaml

from reading_publish import clean_targets, fingerprint, git, stage_metadata

COLLECTION = "app.bsky.feed.post"
LINK = re.compile(r"!?\[([^\]\n]+)\]\(([^\s()]+(?:\([^()]*\)[^\s()]*)*)\)|(https?://[^\s<>]+)")


def compose(body, url):
    """Render inline links and compute facet offsets in UTF-8 bytes."""
    text = ""
    facets = []

    def link(label, target):
        nonlocal text
        start = len(text.encode())
        text += label
        facets.append({
            "index": {"byteStart": start, "byteEnd": len(text.encode())},
            "features": [{"$type": "app.bsky.richtext.facet#link", "uri": target}],
        })

    pos = 0
    for match in LINK.finditer(body):
        text += body[pos:match.start()]
        label, target, bare = match.groups()
        if bare:
            target = label = bare.rstrip(".,!?;:'\"’”")
            while target.endswith(")") and target.count(")") > target.count("("):
                target = label = target[:-1]
        target = urljoin(url, target)
        if target.startswith(("https://", "http://")):
            link(label, target)
        else:
            text += match[0]
        pos = match.end()
        if bare:
            text += bare[len(label):]
    text += body[pos:]
    if not any(f["features"][0]["uri"] == url for f in facets):
        text += "\n\n"
        link(url, url)
    return {"text": text, "facets": facets}


def show(payload):
    text = payload["text"]
    encoded = text.encode()
    count = len(regex.findall(r"\X", text))
    click.echo(f"\n{text}\n")
    for facet in payload["facets"]:
        span = facet["index"]
        label = encoded[span["byteStart"]:span["byteEnd"]].decode()
        target = facet["features"][0]["uri"]
        if label != target:
            click.echo(f"  {label} → {target}")
    click.echo(f"{count}/300 characters · {len(encoded)}/3000 bytes")
    return count <= 300 and len(encoded) <= 3000


def edit_copy(body, url):
    while True:
        payload = compose(body, url)
        fits = show(payload)
        if fits:
            if not click.confirm("Edit the Bluesky copy?", default=False):
                return payload
        elif not click.confirm("Too long for Bluesky. Edit the copy instead of skipping?"):
            return None
        body = click.prompt("Replacement text (backlink added automatically, blank skips)",
                            default="", show_default=False).strip().replace("\\n", "\n")
        if not body:
            return None


def recover(agent, pending):
    """A lost response must never turn a retry into a second public post."""
    saved = json.loads(pending.read_text())
    page = agent.com.atproto.repo.list_records(
        {"repo": agent.me.did, "collection": COLLECTION, "limit": 100})
    for item in page.records:
        value = item.value
        if callable(getattr(value, "model_dump", None)):
            value = value.model_dump(by_alias=True, exclude_none=True)
        elif not isinstance(value, dict):
            value = value.to_dict()
        if value.get("createdAt") == saved["createdAt"] and fingerprint(value.get("text")) == saved["textHash"]:
            return item.uri, saved["hash"]
    raise click.ClickException(f"Previous Bluesky delivery uncertain. Check the account before retrying. "
                               f"Pending receipt: {pending}")


def publish(item, files, login, generate, focused=False):
    path = item.path
    original = files[path]
    header, rest = original.split("\n---\n", 1)
    meta = yaml.safe_load(header[4:])
    article = item.kind == "Article"
    source = [item.url, item.body]
    if article:
        source.extend([item.fields.get("title"), item.fields.get("summary")])
    digest = fingerprint(source)
    existing = meta.get("blueskyUri")
    if existing and meta.get("blueskyHash") == digest:
        click.echo(f"Bluesky unchanged · {existing}")
        return
    mode = "article teaser" if article else "full text"
    if not focused and not click.confirm(f"Share the {mode} on Bluesky?"):
        return
    clean_targets(files)
    agent = login()
    pending = Path(git("rev-parse", "--git-path", "atmosphere-pending").strip()) / fingerprint(
        [agent.me.did, item.url])
    if pending.exists():
        uri, digest = recover(agent, pending)
        click.echo(f"Recovered previous Bluesky post {uri}. No new post sent.")
    else:
        if existing:
            click.echo(f"Already shared at {existing}. The original Bluesky post will remain public.")
            if not click.confirm("Prepare a new correction post?"):
                return
        body = item.body
        if article:
            body = item.fields.get("summary") or item.fields.get("title") or body.splitlines()[0]
            if click.confirm("Generate a teaser from the article using the configured language model?"):
                try:
                    body = generate(item.body)
                except click.ClickException as error:
                    click.echo(f"{error}. Using the local teaser.")
        payload = edit_copy(str(body), item.url)
        if not payload or not click.confirm(f"Publish this publicly on Bluesky as @{agent.me.handle}?"):
            click.echo("Bluesky skipped.")
            return
        clean_targets(files)
        stamp = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        record = {"$type": COLLECTION, "createdAt": stamp, **payload}
        pending.parent.mkdir(exist_ok=True)
        with pending.open("x") as receipt:
            json.dump({"hash": digest, "createdAt": stamp, "textHash": fingerprint(payload["text"])}, receipt)
        try:
            uri = agent.com.atproto.repo.create_record({
                "repo": agent.me.did, "collection": COLLECTION, "record": record,
            }).uri
        except Exception as error:
            raise click.ClickException(f"Bluesky delivery unconfirmed ({type(error).__name__}). "
                                       "Retry to check the account before sending again.") from error

    header = re.sub(r"^bluesky(?:Uri|Hash):[^\n]*\n?", "", header, flags=re.M).rstrip("\n")
    updated = f"{header}\nblueskyUri: {uri}\nblueskyHash: {digest}\n---\n{rest}"
    stage_metadata(files, {path: updated})
    pending.unlink()
    click.echo(f"Bluesky · {uri} · metadata staged")
