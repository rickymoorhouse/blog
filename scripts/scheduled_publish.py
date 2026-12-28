#!/usr/bin/env python3
"""Publish changes to main and newly due Hugo pages in a dedicated publisher checkout."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import fcntl
import io
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

import publication_state as publication

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".preview/scheduler"
LABEL = "uk.rickymoorhouse.blog-publisher"
SECTIONS = {"blog", "microblog", "talks", "shows", "reading", "photos"}


def output(*args):
    return subprocess.check_output(args, text=True).strip()


def clean_main():
    if output("git", "branch", "--show-current") != "main" or output(
        "git", "status", "--porcelain", "--untracked-files=normal"
    ):
        raise RuntimeError("Publisher needs a clean main checkout")


def sync():
    clean_main()
    subprocess.run(
        ["git", "pull", "--ff-only", "--quiet", "origin", "main"],
        check=True,
        timeout=90,
    )
    target = output("git", "rev-parse", "FETCH_HEAD")
    clean_main()
    if output("git", "rev-parse", "HEAD") != target:
        raise RuntimeError("Publisher is ahead of origin/main")
    return target


def candidates(listing, since, now):
    for row in csv.DictReader(io.StringIO(listing)):
        if row["kind"] != "page" or row["section"] not in SECTIONS or row["draft"] != "false":
            continue
        published = datetime.fromisoformat(row["publishDate"].replace("Z", "+00:00"))
        if published > now:
            print("Scheduled", published.isoformat(), row["path"])
            continue
        expiry = row["expiryDate"]
        if expiry and not expiry.startswith("0001-") and datetime.fromisoformat(expiry.replace("Z", "+00:00")) <= now:
            continue
        if published >= since:
            yield row["path"].removeprefix("content/")


def record_status(name, value):
    temp = STATE / (name + ".tmp")
    temp.write_text(value)
    temp.replace(STATE / name)


def save(state):
    temp = STATE / "checkpoint.tmp"
    temp.write_text(json.dumps(state))
    temp.replace(STATE / "checkpoint.json")


def notify(message):
    print(message, flush=True)
    if sys.platform == "darwin":
        try:
            subprocess.run(["osascript", "-e", f'display notification "{message}" with title "Blog publisher"'],
                           check=False, timeout=10)
        except (OSError, subprocess.TimeoutExpired) as error:
            print("Notification failed:", error, file=sys.stderr)


def deploy(commit, due, checkpoint):
    # Isolate the build from ignored files, old output and changes during a build.
    with tempfile.TemporaryDirectory() as directory:
        site = Path(directory) / "site"
        subprocess.run(["git", "clone", "--quiet", "--shared", "--no-checkout", str(ROOT), str(site)], check=True)
        subprocess.run(["git", "checkout", "--quiet", "--detach", commit], cwd=site, check=True)
        subprocess.run(["./scripts/build.sh"], cwd=site, check=True)
        subprocess.run([sys.executable, "scripts/validate.py"], cwd=site, check=True)
        # Even a CSS-only deployment must be distinguishable from the previous build.
        manifest_path = site / "public/publication.json"
        manifest = json.loads(manifest_path.read_text())
        deployment = uuid.uuid4().hex
        manifest["deployment"] = deployment
        manifest_path.write_text(json.dumps(manifest, sort_keys=True))
        pages = manifest["pages"]
        expected = {key: pages[key] for key in due}
        if sync() != commit:
            raise RuntimeError("main changed during build, retrying next run")
        # A partial upload can expose publication.json before the rest of the site.
        save({**checkpoint, "retry": list(due)})
        subprocess.run(["./scripts/deploy.sh", "production"], cwd=site, check=True, timeout=3600)
    for delay in (0, 10, 30):
        time.sleep(delay)
        live = publication.deployed(deployment=deployment)
        if live and all(live.get(k) == entry and publication.verify(entry) == "Live"
                        for k, entry in expected.items()):
            return
    raise RuntimeError("Could not verify deployment or scheduled pages")


def check(publish):
    checkpoint = STATE / "checkpoint.json"
    previous = json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
    now = datetime.now(timezone.utc)
    if publish and not previous:
        # Retain the first catch-up window even through a prolonged outage.
        previous = {"checked": (now - timedelta(days=1)).isoformat()}
        save(previous)
    commit = sync() if publish else output("git", "rev-parse", "HEAD")
    since = datetime.fromisoformat(previous["checked"]) if previous else now - timedelta(days=1)
    # Older checkpoints recorded the last observed HEAD even when nothing shipped.
    changed = previous.get("deployed_commit") != commit
    if changed:
        print("Pending main deployment:", commit, flush=True)
        since = min(since, now - timedelta(days=1))
    paths = {publication.digest(path): path for path in candidates(output("hugo", "list", "all"), since, now)}
    due = {}
    if paths:
        live = publication.deployed()
        if live is None:
            raise RuntimeError("Live publication manifest unavailable")
        due = {k: path for k, path in paths.items() if k in previous.get("retry", []) or k not in live}
        if due:
            print("Due:", ", ".join(due.values()), flush=True)
    if not publish:
        if not changed and not due:
            print("Nothing due")
        return

    if changed or due:
        deploy(commit, due, {**previous, "checked": since.isoformat()})
    checkpoint_data = {"checked": now.isoformat(), "deployed_commit": commit}
    if changed or due:
        checkpoint_data["deployed_at"] = datetime.now(timezone.utc).isoformat()
    elif previous.get("deployed_at"):
        checkpoint_data["deployed_at"] = previous["deployed_at"]
    save(checkpoint_data)
    if changed or due:
        notify(f"Published and verified main {commit[:10]} ({len(due)} scheduled)" if changed
               else "Published and verified scheduled posts")


def agent():
    mise = shutil.which("mise")
    if not mise:
        raise RuntimeError("mise is required")
    log = str(Path.home() / "Library/Logs" / (LABEL + ".log"))
    return dict(Label=LABEL, WorkingDirectory=str(ROOT),
                ProgramArguments=[mise, "run", "scheduled-publish", "--publish"],
                EnvironmentVariables=dict(PATH=os.environ["PATH"], TZ="UTC", GIT_TERMINAL_PROMPT="0"),
                RunAtLoad=True, StartCalendarInterval=[dict(Minute=m) for m in range(0, 60, 5)],
                StandardOutPath=log, StandardErrorPath=log)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--publish", action="store_true", help="Sync origin/main and publish new commits or due pages")
    mode.add_argument("--plist", action="store_true", help="Print a launchd agent for this checkout")
    mode.add_argument("--dry-run", action="store_true", help="Compare the local checkout with production without syncing or deploying (default)")
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ.update(TZ="UTC", GIT_TERMINAL_PROMPT="0", PYTHONUNBUFFERED="1")
    os.environ.pop("SITE_DESTINATION", None)
    if args.plist:
        plistlib.dump(agent(), sys.stdout.buffer)
        return
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / "lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Publisher already running")
            return
        failed = STATE / "failure"
        try:
            print(datetime.now(timezone.utc).isoformat(), "publish" if args.publish else "dry run", flush=True)
            if args.publish:
                record_status("attempted", datetime.now(timezone.utc).isoformat())
            check(args.publish)
            if args.publish:
                failed.unlink(missing_ok=True)
        except Exception as error:
            if args.publish:
                first_failure = not failed.exists()
                record_status("failure", str(error)[:1000] or type(error).__name__)
                if first_failure:
                    notify("Blog publication check failed. See the publisher log.")
            raise


if __name__ == "__main__":
    main()
