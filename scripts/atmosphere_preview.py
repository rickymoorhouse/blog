"""Read-only publishing preview of an index or commit, without a network client."""
import json
import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import PurePosixPath
from urllib.parse import urljoin

import click
import yaml

from reading_publish import CAT, EVENTS, SITE, check_sources, corrected_events, git

DELIVERY = {"atUri", "documentHash", "bookHiveHash", "bookHiveUri", "hiveId", "blueskyUri", "blueskyHash"}


def content(record):
    return {k: v for k, v in record.items() if k not in DELIVERY}


def markdown(text):
    header, sep, body = text.removeprefix("---\n").partition("\n---\n")
    if not text.startswith("---\n") or not sep:
        raise ValueError("missing YAML front matter")
    fields = yaml.safe_load(header)
    if not isinstance(fields, dict):
        raise ValueError("invalid YAML front matter")
    return content(fields), body.strip()


def canonical(path, fields):
    """Follow the blog and microblog permalink patterns in config.yaml."""
    if fields.get("url"):
        return urljoin(SITE + "/", fields["url"])
    file = PurePosixPath(path)
    basename = file.parent.name if file.stem == "index" else file.stem
    article = path.startswith("content/blog/")
    slug = fields.get("slug") or (fields.get("title") if article else None) or basename
    slug = re.sub(r"\s+", "-", re.sub(r"[^\w.\s-]", "", str(slug).strip().lower()))
    if article:
        year = str(fields.get("date", ""))[:4]
        if not re.fullmatch(r"\d{4}", year):
            raise ValueError("missing article date")
        return f"{SITE}/blog/{year}/{slug}/"
    return f"{SITE}/microblog/{slug}/"


@dataclass
class Item:
    kind: str
    path: str
    url: str
    fields: dict
    body: str
    reading: tuple | None = None
    event_id: str | None = None

    def heading(self):
        source = f"{self.event_id} · {self.path}" if self.event_id else self.path
        click.echo(f"\n{self.kind} · {source}\n{self.url}")


def display(item, teaser=None):
    from bluesky_publish import compose, show
    item.heading()
    body, fields, reading = item.body, item.fields, item.reading
    if body:
        article = item.kind == "Article"
        click.echo("Standard.site · " + ("selected by default" if article else "off by default"))
        if fields.get("title"):
            click.echo(fields["title"])
        for key in ("date", "summary", "tags", "featured"):
            if fields.get(key):
                click.echo(f"  {key}: {fields[key]}")
        click.echo(body)
        suggestion = body
        if article:
            suggestion = teaser(body, item.url) if teaser else fields.get("summary") or fields.get("title") or body.splitlines()[0]
        click.echo("Bluesky · optional " + ("teaser" if article else "full text"))
        if not show(compose(str(suggestion), item.url)):
            click.echo("Too long for Bluesky. Edit or skip before publishing.")
    if reading:
        work, event = reading
        stamp = event.get("finishedAt") or event.get("posted")
        rating = "★" * event["rating"] if event.get("rating") else "keep existing rating"
        click.echo("BookHive · optional" if stamp else "BookHive · needs a finish timestamp")
        click.echo(f"{work['title']} by {work['author']} · finished {stamp or event['year']} · {rating}")
        review = body.partition("\n\n")[2].strip()
        click.echo(f"Optional review: {review}" if review else "Keep existing review")


def select_items(post=None, event_id=None, commit=None, publishing=False):
    revision, parent = "", "HEAD"
    if commit is not None:
        resolved = subprocess.run(["git", "rev-parse", "--verify", "--end-of-options", f"{commit}^{{commit}}"],
                                  capture_output=True, text=True)
        if resolved.returncode:
            raise click.ClickException(f"Unknown commit {commit!r}")
        revision = resolved.stdout.strip()
        parent = revision + "^"
        parents = git("rev-list", "--parents", "-n", "1", revision).split()
        diff = (["diff", parent, revision] if len(parents) > 1 else
                ["diff-tree", "--root", "--no-commit-id", "-r", revision])
    else:
        diff = ["diff", "--cached"]
    changed = set(git(*diff, "--name-only", "-z", "--no-renames").split("\0")) - {""}

    @lru_cache(None)
    def read(path, rev=revision):
        result = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True)
        if result.returncode:
            return None
        return result.stdout.decode("utf-8")

    def required(path):
        data = read(path)
        if data is None:
            raise click.ClickException(f"Missing {path} in {revision or 'the index'}. Stage all sources together.")
        return data

    def unchanged(path, fields, body):
        former = read(path, parent)
        if not former:
            return False
        try:
            return (fields, body) == markdown(former)
        except (ValueError, yaml.YAMLError):
            return False  # A repaired post should be eligible.

    def skip(path, reason):
        click.echo(f"Skipped {path} · {reason}")

    if post:
        post = str(PurePosixPath(post))
        required(post)
        changed = {post}
    if event_id:
        changed = set()
    items, files = [], {}
    notes = set()
    journal_reported = False
    if event_id or {CAT, EVENTS} & changed or any(p.startswith("content/microblog/") for p in changed):
        events = json.loads(read(EVENTS) or "{}")
        catalogue = json.loads(read(CAT) or "{}")
        if event_id and event_id not in events:
            raise click.ClickException(f"Unknown reading event {event_id}")
        before = json.loads(read(EVENTS, parent) or "{}") if EVENTS in changed else events
        previous = json.loads(read(CAT, parent) or "{}") if CAT in changed else catalogue
        corrected = corrected_events(events, catalogue, previous)
        for key, event in events.items():
            refs = {s for s in event["sources"] if s.startswith("content/microblog/")}
            notes.update(refs)
            book = event["book"]
            work = catalogue.get(book, {})
            updated = content(before.get(key, {})) != content(event)
            if event_id and key != event_id:
                continue
            if not event_id and not (updated or key in corrected or changed & refs):
                if before.get(key) != event:
                    skip(key, "delivery metadata only")
                    journal_reported = True
                continue
            if event.get("status"):
                skip(key, event["status"])
                continue
            if not work:
                raise click.ClickException(f"Missing catalogue entry for {book}")
            files.update({CAT: required(CAT), EVENTS: required(EVENTS)})
            note = check_sources(work, event, files, required)
            fields, body = {}, ""
            if note:
                fields, body = markdown(files[note])
                if fields.get("draft"):
                    skip(note, "draft")
                    continue
                if not (event_id or post or updated or key in corrected) and unchanged(note, fields, body):
                    skip(note, "metadata only")
                    continue
                fields["title"] = "Finished reading: " + work["title"]
            route = event.get("post") or f"/reading/{event['year']}/"
            items.append(Item("Reading note" if note else "Journal only", note or EVENTS,
                              SITE + route, fields, body, (work, event), key))

    for path in sorted(changed - notes):
        if path in (CAT, EVENTS, "data/books.json") or path.startswith("content/reading/"):
            if not journal_reported and not items:
                skip(path, "journal data without a changed finished entry")
            continue
        if not path.endswith(".md") or not path.startswith(("content/blog/", "content/microblog/")) or path.endswith("/_index.md"):
            skip(path, "not an article or microblog")
            continue
        text = read(path)
        if text is None:
            skip(path, "deleted")
            continue
        try:
            fields, body = markdown(text)
            if fields.get("draft") or not body:
                skip(path, "draft" if fields.get("draft") else "empty post")
                continue
            if not post and unchanged(path, fields, body):
                skip(path, "metadata only")
                continue
            article = path.startswith("content/blog/")
            if not article and re.search(r"finished reading|currently reading|started reading|📚|📖|[★⭐]", body, re.I):
                if publishing:
                    raise click.ClickException(f"Stage the catalogue and event linking {path} before publishing.")
                skip(path, "reading note without a linked staged event")
                continue
            url = canonical(path, fields)
        except (ValueError, yaml.YAMLError) as error:
            skip(path, str(error))
            continue
        files[path] = text
        items.append(Item("Article" if article else "Microblog", path, url, fields, body))
    return items, files


def preview(post=None, event_id=None, commit=None, teaser=None):
    click.echo("Atmosphere preview · " + (commit or "Git index"))
    items, _ = select_items(post, event_id, commit)
    for item in items:
        display(item, teaser)
    click.echo(f"\n{len(items)} item{'s' if len(items) != 1 else ''} · preview only")
