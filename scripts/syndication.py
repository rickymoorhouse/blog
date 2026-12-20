"""Import existing delivery references without modifying authored files."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
import re
import subprocess
from pathlib import Path

import publication_state as publication

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "data/syndication.json"
DOCUMENT = re.compile(r"at://(did:[a-z]+:[A-Za-z0-9._:%-]+)/site\.standard\.document/([A-Za-z0-9._~:-]+)")


def reader_url(uri):
    match = DOCUMENT.fullmatch(uri)
    if not match or match[2] in (".", ".."):
        raise ValueError(f"Invalid Standard.site document URI: {uri}")
    return f"https://standard-reader.app/a/{match[1]}/{match[2]}"


def inventory():
    paths = subprocess.check_output(["git", "ls-files", "-z", "--", "content"], cwd=ROOT)
    for name in paths.decode().split("\0"):
        path = ROOT / name
        if not name.endswith(".md") or path.name == "_index.md" or not path.is_file():
            continue
        header = path.read_text().removeprefix("---\n").partition("\n---\n")[0]
        uri = re.search(r"""^atUri:[ \t]*['"]?([^'"\s]+)""", header, re.M)
        key = name.removeprefix("content/")
        if uri or key.startswith(("blog/", "microblog/", "talks/", "shows/")):
            yield key, uri[1] if uri else None, header


def load():
    return json.loads(MAP.read_text()) if MAP.exists() else {}


def import_links():
    records = load()
    for key, uri, header in inventory():
        if not uri:
            continue
        destinations = records.setdefault(key, {}).setdefault("destinations", {})
        doc = destinations.setdefault("standard-site", {})
        if doc.get("uri", uri) != uri:
            raise ValueError(f"Conflicting Standard.site references for {key}")
        doc.update(uri=uri, url=reader_url(uri))
        legacy = re.search(r"^bsky: +([a-z0-9]+)$", header, re.M)
        if legacy:
            did = uri.split("/")[2]
            destinations.setdefault("bluesky", {
                "uri": f"at://{did}/app.bsky.feed.post/{legacy[1]}",
                "url": f"https://bsky.app/profile/{did}/post/{legacy[1]}",
            })
    output = json.dumps(records, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if not MAP.exists() or MAP.read_text() != output:
        temporary = MAP.with_suffix(".json.tmp")
        temporary.write_text(output)
        temporary.replace(MAP)
    print(f"{len(records)} mapped posts")


def status():
    records = load()
    pages = publication.deployed()
    seen = publication.history(pages)
    counts = Counter()
    rows = []
    for key, uri, header in sorted(inventory(), reverse=True):
        targets = records.get(key, {}).get("destinations", {})
        title = re.search(r"^title: +(.+)$", header, re.M)
        label = title[1].strip("\"'") if title else Path(key).stem
        state = publication.state(key, (ROOT / "content" / key).read_text(), pages, seen)
        counts[state] += 1
        entry = (pages or {}).get(publication.digest(key))
        badge = f'<span class="{state}">{state}</span>'
        if entry:
            badge = f'<a href="{escape(publication.SITE + entry["url"])}">{badge}</a>'
        cells = []
        for name in ("standard-site", "bluesky"):
            target = targets.get(name, {})
            url = target.get("url", "")
            if name == "standard-site" and uri and uri != target.get("uri"):
                cells.append("Check map")
            elif url.startswith("https://"):
                cells.append(f'<a href="{escape(url)}">Open ↗</a>')
            else:
                cells.append("—")
        rows.append(f'<tr data-state="{state}"><td>{escape(label)}<small>{escape(key)}</small></td>'
                    f"<td>{badge}</td><td>{cells[0]}</td><td>{cells[1]}</td></tr>")
    buttons = "".join(f'<button value="{name}">{name} {counts[name]}</button>'
                      for name in ("Draft", "Scheduled", "Unpublished", "Live", "Changed", "Missing", "Unknown"))
    message = ("Checked production inventory" if pages else
               "Production inventory unavailable. Syndication is blocked until it can be verified.")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    path = ROOT / ".preview/syndication.html"
    path.parent.mkdir(exist_ok=True)
    path.write_text("""<!doctype html><html lang="en"><meta charset="utf-8">
<title>Syndication inventory</title>
<style>body{font:16px system-ui;color:#183b38;background:#f8f7f2;margin:4% auto;width:min(94%,1100px)}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:14px;border-bottom:1px solid #ddd}
th{background:#244c48;color:white;position:sticky;top:0}small{display:block;color:#64706e;margin-top:4px}
a{color:#12695f}input{padding:10px;margin-bottom:20px;width:50%}
button,td span{display:inline-block;padding:6px 10px;border:0;border-radius:6px;background:#eae9e2}
button{cursor:pointer;margin:0 5px 12px 0;font:inherit}
button[aria-pressed=true]{background:#244c48;color:white}
.Live{background:#d6efdd;color:#195635}.Changed,.Unpublished{background:#ffedbf;color:#764400}
.Missing{color:#902d20;background:#ffdfd8}.Scheduled{background:#deecfc;color:#254575}
</style>
<h1>Syndication inventory</h1>""" + f"""<p>{message} · {stamp}</p>
<p>Website compares local posts with the deployed build. Delivery links are local records.
A dash means no recorded link.</p>
<div><button value="" aria-pressed="true">All {len(rows)}</button>{buttons}</div>""" + """
<input type="search" aria-label="Filter posts" placeholder="Filter by title, path or state">
<table><thead><tr><th>Post</th><th>Website</th><th>Standard Reader</th><th>Bluesky</th></tr></thead>
<tbody>""" + "".join(rows) + """</tbody></table>
<script>
const input=document.querySelector('input'), buttons=document.querySelectorAll('button')
let state=''
function filter(){
  for(const row of document.querySelectorAll('tbody tr'))
    row.hidden=(state && row.dataset.state!==state) || !row.textContent.toLowerCase().includes(input.value.toLowerCase())
}
input.oninput=filter
for(const button of buttons) button.onclick=()=>{
  state=button.value
  for(const other of buttons) other.setAttribute('aria-pressed',String(other===button))
  filter()
}
</script></html>""")
    print(message)
    print(f"{len(rows)} sources · {dict(counts)} · {path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["import", "status"])
    args = parser.parse_args()
    if args.command == "import":
        import_links()
    else:
        status()
