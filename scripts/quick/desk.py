"""Private dashboard data. No publication commands and no writes to the checkouts."""
from datetime import datetime, timezone
import fcntl
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import uuid

import yaml

BASE = Path(__file__).resolve().parent
SITE = Path(os.getenv("DESK_SITE", "/opt/blog/checkout"))
REPORT = Path.home() / "blog-syndication/.preview/syndication.html"
STAGES = ["Idea", "Up next", "Draft", "Review", "Ready", "Done"]
sys.path.insert(0, str(Path.cwd() / "scripts"))
import publication_state as pub


# Tracker paths saved before the articles moved. Preserve private edits and IDs.
MOVED = {
    "blog/2019/grand-union/day5.md": "blog/2019/grandunion-day5/index.md",
    "blog/2026/12-23-hugo-deploy-bunny.md": "blog/2026/12-29-hugo-deploy-bunny.md",
}


def cards(db):
    for row in db.execute("SELECT * FROM cards ORDER BY modified DESC,rowid"):
        card = dict(row)
        card["source"] = MOVED.get(card["source"], card["source"])
        yield card


def connect():
    db = sqlite3.connect(BASE / "editorial.sqlite")
    db.row_factory = sqlite3.Row
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS cards
            (id TEXT PRIMARY KEY, title TEXT, note TEXT, stage TEXT, category TEXT,
             source TEXT UNIQUE, rev INTEGER DEFAULT 1, modified TEXT DEFAULT CURRENT_TIMESTAMP)""")
        if "attachment" not in {r[1] for r in db.execute("PRAGMA table_info(cards)")}:
            db.execute("ALTER TABLE cards ADD COLUMN attachment TEXT")
        group = ""
        for i, line in enumerate((BASE / "tracker.md").read_text().splitlines()):
            if line.startswith("## "):
                group = line[3:]
            if not line.startswith("- [ ] "):
                continue
            title, _, note = line[6:].partition(" — ")
            match = re.fullmatch(r"\[(.+)\]\(\.\./content/(.+)\)", title)
            stage = {"Up next":"Up next", "Drafts to revisit":"Draft"}.get(group, "Idea")
            db.execute("INSERT OR IGNORE INTO cards(id,title,note,stage,category,source) VALUES(?,?,?,?,?,?)",
                       (f"seed{i}", match[1] if match else title, note, stage, group, match[2] if match else None))
    return db


def change(db, req):
    title, note, stage = (req.get(k) for k in ("title","note","stage"))
    if not (isinstance(title, str) and 0 < len(title.strip()) <= 6000 and isinstance(note, str)
            and len(note) <= 10000 and stage in STAGES):
        return {"error":"Check the title, note and stage."}
    args = (title.strip(), note, stage)
    with db:
        if req.get("id"):
            updated = db.execute("""UPDATE cards SET title=?,note=?,stage=?,rev=rev+1,
                modified=CURRENT_TIMESTAMP WHERE id=? AND rev=?""", (*args, req["id"], req.get("rev")))
            if not updated.rowcount:
                return {"error":"This item changed elsewhere. Copy your edits and refresh."}
        else:
            src = req.get("source") or None
            if src and src not in {row["source"] for row in articles()[0]}:
                return {"error":"Draft unavailable."}
            attachment = req.get("attachment")
            if attachment and (not isinstance(attachment, dict) or attachment.get("kind") not in
                               {"photo", "book", "place", "link", "quote"} or len(json.dumps(attachment)) > 16000):
                return {"error":"Invalid attachment."}
            db.execute("INSERT INTO cards(title,note,stage,id,category,source,attachment) VALUES(?,?,?,?,?,?,?)",
                       (*args, uuid.uuid4().hex, "Private", src, json.dumps(attachment) if attachment else None))
    return {"ok":True}


def articles():
    drafts, scheduled, posts, skipped = [], [], [], 0
    content = SITE / "content"
    files = {p.relative_to(content).as_posix(): p for section in
             ("blog","microblog","photos","talks","shows","reading") for p in (content/section).rglob("*.md")}
    for src, path in files.items():
        if path.name == "_index.md" or path.is_symlink():
            continue
        try:
            header, sep, body = path.read_text().removeprefix("---\n").partition("\n---\n")
            if not sep:
                continue
            meta = yaml.load(header, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
            if not isinstance(meta, dict):
                continue
            date = str(meta.get("publishDate") or meta.get("date") or "")[:25]
            row = dict(title=str(meta.get("title") or body.strip()[:95] or path.stem),
                       date=date[:10], source=src)
            if meta.get("draft"):
                row.update(body=body.strip(),
                           checks=[name for name, ok in (("Summary",meta.get("summary") or meta.get("description")),
                           ("Featured image",meta.get("featured") or meta.get("hideImages")),
                           ("Tags",meta.get("tags"))) if not ok])
                drafts.append(row)
            elif date:
                when = datetime.fromisoformat(date.replace("Z","+00:00"))
                if not when.tzinfo:
                    when = when.replace(tzinfo=timezone.utc)
                row["date"] = when.isoformat()
                (scheduled if when > datetime.now(timezone.utc) else posts).append(row)
        except (OSError, ValueError, yaml.YAMLError):
            skipped += 1
    by_date = lambda r: r["date"]
    return sorted(drafts,key=by_date,reverse=True), sorted(scheduled,key=by_date), sorted(posts,key=by_date,reverse=True), skipped


class Inventory(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.current = [], None

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag == "tr" and data.get("data-state") == "Live":
            self.current = {k: data.get("data-"+k) for k in ("standard-site","bluesky","grain","sifa")}
        elif tag == "small":
            self.current = None

    def handle_data(self, text):
        if self.current and text.strip():
            self.rows.append(dict(self.current, title=text.strip()))
            self.current = None

    def handle_endtag(self, tag):
        if tag == "tr":
            self.current = None


def snapshot():
    drafts, scheduled, posts, skipped = articles()
    scheduler = SITE / ".preview/scheduler"
    checkpoint = scheduler / "checkpoint.json"
    info = json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
    def status(name):
        try:
            return (scheduler / name).read_text().strip()
        except FileNotFoundError:
            return None

    error = status("failure")
    retry = info.get("retry", [])
    titles = {pub.digest(r["source"]): r["title"] for group in (posts, scheduled, drafts)
              for r in group} if retry else {}
    busy = False
    if (scheduler / "lock").exists():
        with (scheduler / "lock").open() as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except BlockingIOError:
                busy = True
    queue = [json.loads(p.read_text()) for p in (BASE/"queue").glob("*.json")]
    inventory = Inventory()
    report_date = None
    if REPORT.exists():
        inventory.feed(REPORT.read_text())
        report_date = REPORT.stat().st_mtime * 1000
    pages = pub.deployed()
    recent = []
    published = {}
    # Editorial can refer to articles well outside the recent activity window.
    if pages:
        db = connect()
        try:
            for card in cards(db):
                src = card["source"]
                entry = src and pages.get(pub.digest(src))
                if entry:
                    published[src] = pub.SITE + entry["url"]
        finally:
            db.close()
    if pages:
        for row in posts:
            entry = pages.get(pub.digest(row["source"]))
            if entry:
                recent.append(dict(row, url=pub.SITE+entry["url"]))
            if len(recent) == 30:
                break
    return dict(drafts=drafts, scheduled=scheduled, recent=recent, published=published, live=bool(pages), skipped=skipped,
                checked=info.get("checked"), commit=info.get("deployed_commit","")[:8],
                failed=error is not None, publisher_error=error, busy=busy, retry=len(retry),
                attempted=status("attempted"), deployed_at=info.get("deployed_at"),
                retry_titles=[titles.get(key, "Title unavailable") for key in retry],
                queue=sorted(queue,key=lambda j:j["stamp"],reverse=True),
                report=report_date, rows=inventory.rows)


def main():
    os.umask(0o077)
    action = sys.argv[1]
    if action == "overview":
        return snapshot()
    db = connect()
    if action == "cards":
        return list(cards(db))
    if action == "edit":
        try:
            req = json.load(sys.stdin)
            if isinstance(req, dict):
                return change(db, req)
        except sqlite3.IntegrityError:
            return {"error":"Already tracked. Refresh to see the saved entry."}
    return {"error":"Invalid request."}


if __name__ == "__main__":
    print(json.dumps(main()))
