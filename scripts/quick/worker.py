"""Durable quick-post queue. Run from the shared automation checkout."""
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HOME = Path(__file__).resolve().parent
QUEUE = HOME / "queue"
sys.path.insert(0, str(Path.cwd() / "scripts"))
import bluesky_publish as sky
import photo_delivery
import post_publish as post
import publication_state as site
import syndication


def save(path, job, status, done=False):
    job.update(status=status, done=done)
    with tempfile.NamedTemporaryFile(dir=QUEUE, mode="w", delete=False) as f:
        json.dump(job, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)


def submit(req):
    if not isinstance(req, dict):
        return {"error": "Invalid request."}
    uid, text, share = req.get("id"), req.get("text"), req.get("bluesky", False)
    if not (isinstance(uid, str) and re.fullmatch("[a-f0-9]{32}", uid)
            and isinstance(text, str) and 0 < len(text.strip()) <= 6000
            and isinstance(share, bool) and "\x00" not in text):
        return {"error": "Check your note and try again."}
    if re.search(r"{{[<%]", text):
        return {"error": "Use the editor for Hugo shortcodes."}
    path = QUEUE / (uid + ".json")
    stamp = dt.datetime.now().astimezone().replace(microsecond=0).isoformat()
    slug = stamp[:10] + "-" + uid[:12]
    url = site.SITE + "/microblog/" + slug + "/"
    if share and not sky.show(sky.compose(text, url)):
        return {"error": "Too long for Bluesky including the blog link. Shorten it or choose blog only."}
    job = dict(id=uid, text=text, bluesky=share, slug=slug, stamp=stamp,
               status="Queued on Aerie for publication.", done=False)
    # A hard link installs one complete job per submission, even on concurrent retries.
    with tempfile.NamedTemporaryFile(dir=QUEUE, mode="w") as f:
        json.dump(job, f)
        f.flush()
        os.fsync(f.fileno())
        try:
            os.link(f.name, path)
        except FileExistsError:
            old = json.loads(path.read_text())
            if (old["text"], old["bluesky"]) != (text, share):
                return {"error": "Aerie already accepted the previous version. Reload to check its status.", "conflict": True}
    return {"id": uid}


def git(*args):
    return subprocess.check_output(["git", *args], text=True, timeout=45).strip()


def commit(path, message):
    git("add", "--", path)
    if git("diff", "--cached", "--name-only", "--", path):
        git("commit", "-qm", message, "--", path)
    git("push", "origin", "HEAD:main")


def share_live(path, job, key, entry):
    # Never fold the dashboard's unreviewed receipt changes into a quick post.
    if git("status", "--porcelain", "--", "data/syndication.json"):
        save(path, job, "Blog live. Waiting for review of syndication changes on Aerie.")
        return
    records = syndication.load()
    uri = job.get("uri")
    if not uri:
        job["uri"] = uri = f"at://{post.DID}/{sky.COLLECTION}/{photo_delivery.tid()}"
        save(path, job, "Blog live. Checking Bluesky.")
    targets = records.setdefault(key, {}).setdefault("destinations", {})
    if targets.get("bluesky", {}).get("uri", uri) != uri:
        raise ValueError("Existing receipt")
    remote = post.public_records(sky.COLLECTION)
    existing = post.resolve(key, "bluesky", {}, records, entry["url"], remote)
    if existing and existing != uri:
        raise ValueError("Existing link")
    payload = sky.compose(job["text"], site.SITE + entry["url"])
    if not sky.show(payload):
        raise ValueError("Invalid length")
    record = {"$type": sky.COLLECTION, "createdAt": job["stamp"], **payload}
    rkey = uri.rsplit("/", 1)[1]
    if uri not in remote:
        agent = post.sign_in()
        if agent.me.did != post.DID:
            raise ValueError("Wrong account")
        result = agent.com.atproto.repo.create_record(dict(
            repo=post.DID, collection=sky.COLLECTION, rkey=rkey, record=record))
        if result.uri != uri:
            raise ValueError("Unexpected URI")
        remote = post.public_records(sky.COLLECTION)
    actual = remote[uri]["value"]
    for facet in actual.get("facets", []):
        if facet.get("$type") == "app.bsky.richtext.facet":
            del facet["$type"]
        if facet["index"].get("$type") == "app.bsky.richtext.facet#byteSlice":
            del facet["index"]["$type"]
    if actual != record:
        raise ValueError("Different record")
    targets["bluesky"] = {"uri": uri, "url": f"https://bsky.app/profile/{post.DID}/post/{rkey}"}
    syndication.save(records)
    commit("data/syndication.json", "Record Bluesky delivery for " + job["slug"])
    save(path, job, "Published on the blog and shared on Bluesky.", True)


def process(path, job):
    slug = job["slug"]
    key = "microblog/" + slug + ".md"
    note = Path("content") / key
    body = f"---\ndate: {job['stamp']}\n---\n\n{job['text']}\n"
    if git("branch", "--show-current") != "main":
        raise ValueError("Wrong branch")
    git("pull", "--no-rebase", "--ff-only", "origin", "main")
    ahead = git("log", "--format=%s", "origin/main..HEAD")
    if ahead and ahead not in ("Microblog: " + slug, "Record Bluesky delivery for " + slug):
        save(path, job, "Waiting for review of an unpublished commit on Aerie.")
        return
    if not job.get("pushed"):
        if not note.exists():
            with note.open("x") as f:
                f.write(body)
        if note.read_text() != body:
            raise ValueError("Different note")
        commit(str(note), "Microblog: " + slug)
        job["pushed"] = True
        save(path, job, "Sent to the blog. Waiting for deployment.")
    if note.read_text() != body:
        raise ValueError("Edited note")
    pages = site.deployed()
    if site.state(key, body, pages) != "Live":
        return
    entry = pages[site.digest(key)]
    if entry["url"] != "/microblog/" + slug + "/" or site.verify(entry) != "Live":
        return
    if job["bluesky"]:
        share_live(path, job, key, entry)
    else:
        save(path, job, "Published on the blog.", True)


def drain():
    for path in sorted(QUEUE.glob("*.json")):
        job = json.loads(path.read_text())
        if job["done"]:
            continue
        # flock on the checkout directory also covers aliases through symlinks.
        # Busy is normal and must not consume a delivery retry.
        fd = os.open(".", os.O_RDONLY)
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return
            job = json.loads(path.read_text())
            if not job["done"]:
                process(path, job)
        except Exception as error:
            print(path.stem, type(error).__name__, file=sys.stderr)
            job["errors"] = job.get("errors", 0) + 1
            stop = job["errors"] >= 5
            phase = "Bluesky" if job.get("uri") else "Blog"
            save(path, job, phase + (" needs review on Aerie. Do not repost." if stop else " check failed. Retrying."), stop)
        finally:
            os.close(fd)


if __name__ == "__main__":
    QUEUE.mkdir(mode=0o700, exist_ok=True)
    if sys.argv[1] == "submit":
        from contextlib import redirect_stdout
        with redirect_stdout(sys.stderr):
            result = submit(json.load(sys.stdin))
        print(json.dumps(result))
    elif sys.argv[1] == "drain":
        drain()
