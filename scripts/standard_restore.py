"""Create missing Standard.site documents at their original record keys."""
from collections import Counter
from dataclasses import dataclass
from html.parser import HTMLParser
import io
import os
import sys
from pathlib import Path
import re
import subprocess

import click
import yaml

import atmosphere
from atmosphere_preview import Item
import publication_state as publication
from reading_publish import DOCUMENT, clean_targets, document_record, indexed_cover
import standard_inventory as standard

DID = atmosphere.BLOG_DID.split("/")[2]
PREFIX = f"at://{DID}/{DOCUMENT}/"


@dataclass
class Candidate:
    key: str
    uri: str | None
    entry: dict
    text: str
    record: dict
    cover: bytes | None


class Gallery(HTMLParser):
    """Use only the photographs Hugo displayed on the verified page."""

    def __init__(self, path):
        super().__init__()
        self.path = path
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag == "figure":
            src = dict(attrs).get("data-photo-source") or ""
            if src.startswith(self.path) and src not in self.images:
                self.images.append(src)


def markdown(text, fields, entry, html):
    body = text.partition("\n---\n")[2].strip().replace("<!--more-->", "")
    if not body and fields.get("summary") and fields.get("link"):
        body = f"{fields['summary']}\n\n[Read the original article]({fields['link']})"
    if not body:
        gallery = Gallery(entry["url"])
        gallery.feed(html.decode())
        body = "\n\n".join(f"![]({src})" for src in gallery.images)
    body = re.sub(r'\{\{<\s*(?:fig|diagram)\s+"([^"]+)"\s*>\}\}', r'![](\1)', body)

    def figure(match):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', match[2]))
        suffixes = ("1", "2") if match[1] == "photopair" else ("",)
        images = []
        for suffix in suffixes:
            src = attrs.get("src" + suffix)
            if not src:
                return match[0]
            alt = attrs.get("alt" + suffix) or attrs.get("title", "")
            images.append(f"![{alt}]({src})")
            if attrs.get("caption" + suffix):
                images.append(attrs["caption" + suffix])
        return "\n\n".join(images)

    body = re.sub(r'\{\{<\s*(figure|photofull|photopair)\s+(.*?)>\}\}', figure, body)
    if not body.strip() or re.search(r"\{\{[<%]", body):
        raise ValueError("empty body or unsupported Hugo shortcode")
    return body


def cover_image(path, name):
    if not name:
        return None
    data = indexed_cover(path, name)
    if data is None:
        return None
    try:
        from PIL import Image, ImageOps
    except ImportError as error:
        raise click.ClickException("Use venv/bin/python or install Pillow for featured images.") from error

    with Image.open(io.BytesIO(data)) as original:
        converted = ImageOps.exif_transpose(original).convert("RGB")
    converted.thumbnail((1600, 1600))
    output = io.BytesIO()
    converted.save(output, "JPEG", quality=88, optimize=True)
    if output.tell() >= 1_000_000:
        raise ValueError("cover exceeds 1 MB after resizing")
    return output.getvalue()


def duplicate(candidate, remote):
    if candidate.uri in remote:
        return True
    path = standard.route(candidate.entry["url"])
    title = candidate.record["title"].strip().casefold()
    return any(path in (standard.route(doc.get("canonicalUrl")), standard.route(doc.get("path")))
               or title == (doc.get("title") or "").strip().casefold() for doc in remote.values())


def record_key(uri, prefix):
    rkey = uri.removeprefix(prefix)
    if not uri.startswith(prefix) or not re.fullmatch(r"[A-Za-z0-9._~:-]{1,512}", rkey) or rkey in (".", ".."):
        raise ValueError("unexpected account, collection or record key")
    return rkey


def prepare(key, uri, entry, text, fields):
    if not publication.supports_standard_site(key):
        raise ValueError("This content type cannot be published to Standard.site.")
    if uri is not None:
        record_key(uri, PREFIX)
    path = Path("content") / key
    clean_targets({str(path): text})
    state, html = publication.checked_page(entry)
    if state != "Live":
        raise ValueError(f"live page check returned {state}")
    body = markdown(text, fields, entry, html)
    item = Item("Article", str(path), publication.SITE + entry["url"], fields, body)
    record = document_record(atmosphere.BLOG_DID, DID, atmosphere.strip_markdown, item)
    return Candidate(key, uri, entry, text, record, cover_image(path, fields.get("featured")))


def plan(year, sources, records, pages, remote):
    checks, _ = standard.compare(sources, records, pages, remote)
    counts = Counter()
    batch = []
    for key, _, _ in sources:
        if not key.startswith("blog/"):
            continue
        text = (Path("content") / key).read_text()
        try:
            fields, _ = publication.source(text)
            if str(fields.get("date", ""))[:4] != str(year):
                continue
            state = publication.state(key, text, pages)
            check, uri = checks[key]
            if state != "Live" or check != "Missing remotely":
                counts[state if state != "Live" else check] += 1
                continue
            entry = pages[publication.digest(key)]
            candidate = prepare(key, uri, entry, text, fields)
            if duplicate(candidate, remote):
                raise ValueError("possible existing document with matching URL or title")
        except (ValueError, yaml.YAMLError, click.ClickException, OSError, subprocess.CalledProcessError) as error:
            click.echo(f"Skipped {key} · {error}")
            continue
        batch.append(candidate)
        click.echo(f"{candidate.record['title']} · {candidate.record['canonicalUrl']}\n  {uri}")
    if counts:
        click.echo("Excluded: " + ", ".join(f"{n} {s}" for s, n in sorted(counts.items())))
    return batch


def restore_one(repo, candidate):
    clean_targets({"content/" + candidate.key: candidate.text})
    if duplicate(candidate, standard.documents()):
        raise click.ClickException("record, URL or title already present")
    if publication.verify(candidate.entry) != "Live":
        raise click.ClickException("live version changed or unavailable")
    record = dict(candidate.record)
    try:
        if candidate.cover:
            record["cover"] = repo.upload_blob(candidate.cover).blob
        result = repo.create_record({"repo": DID, "collection": DOCUMENT,
                                     "rkey": candidate.uri.removeprefix(PREFIX), "record": record})
    except Exception as error:
        # A lost response may follow a successful write. Never retry blindly.
        click.echo(f"Write unconfirmed ({type(error).__name__}). Checking public record.")
    else:
        if result.uri != candidate.uri:
            raise click.ClickException("unexpected record URI returned")
    found = standard.documents().get(candidate.uri, {})
    if not found or any(found.get(k) != record[k] for k in ("canonicalUrl", "title", "content", "publishedAt")):
        raise click.ClickException("could not verify restored document. Check status before retrying")


def sign_in():
    # Match the local .env Keychain service without sourcing unrelated credentials.
    if sys.platform == "darwin" and not os.getenv("ATPROTO_APP_PASSWORD"):
        try:
            password = subprocess.check_output(
                ["security", "find-generic-password", "-s", "atproto", "-w"], text=True)
        except subprocess.CalledProcessError as error:
            raise click.ClickException("Set ATPROTO_APP_HANDLE and ATPROTO_APP_PASSWORD.") from error
        return atmosphere.login(handle="rickymoorhouse.uk", password=password.strip())
    return atmosphere.login()


def run(year, preview, sources, records):
    pages = publication.deployed()
    if not pages:
        raise click.ClickException("production inventory unavailable")
    remote = standard.documents()
    click.echo(f"Standard.site · {year} · {DID}")
    batch = plan(year, sources, records, pages, remote)
    click.echo(f"{len(batch)} eligible for restoration.")
    if preview or not batch:
        return
    if not click.confirm(f"Publicly restore {len(batch)} Standard.site documents at their original IDs?", default=False):
        return
    agent = sign_in()
    if agent.me.did != DID:
        raise click.ClickException("signed-in account differs from the publication owner")
    for candidate in batch:
        click.echo(f"Restoring {candidate.key}")
        restore_one(agent.com.atproto.repo, candidate)
        click.echo(f"Verified {candidate.uri}")
    click.echo("Run python3 scripts/syndication.py status to refresh the dashboard.")
