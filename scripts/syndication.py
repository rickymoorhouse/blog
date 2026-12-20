"""Manage syndication records and restore missing Standard.site documents."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from html import escape
import json
import re
import subprocess
from pathlib import Path

import publication_state as publication
import standard_inventory
import talks
import click
import yaml

ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "data/syndication.json"
POST_PREFIXES = ("blog/", "microblog/", "talks/", "shows/")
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
        if uri or key.startswith(POST_PREFIXES):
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
    save(records)


def save(records):
    output = json.dumps(records, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    if not MAP.exists() or MAP.read_text() != output:
        temporary = MAP.with_suffix(".json.tmp")
        temporary.write_text(output)
        temporary.replace(MAP)
    print(f"{len(records)} mapped posts")


def status(reconcile=False):
    records = load()
    pages = publication.deployed()
    seen = publication.history(pages)
    sources = sorted(inventory(), reverse=True)
    remote = standard_inventory.scan()
    checks, unmatched = standard_inventory.compare(sources, records, pages, remote)
    talk_keys = {key for key, _, _ in sources if key.startswith("talks/")}
    report, extras = {}, []
    if talk_keys:
        try:
            report, extras = talks.scan(records, pages)
        except (click.ClickException, OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as error:
            print(f"Sifa unavailable: {error}")
    sifa_counts = Counter(report.get(k, {}).get("state", "Unknown") for k in talk_keys)
    sifa_counts["Sifa only"] = len(extras)
    print(f"Sifa · {dict(sifa_counts)}")
    if reconcile:
        for key in sorted(talk_keys):
            row = report.get(key)
            if row and row["state"] == "Matched":
                target = records.setdefault(key, {}).setdefault("destinations", {}).setdefault("sifa", {})
                target.update(talks.receipt(row["deliveries"][0]))

        for key, (state, uri) in checks.items():
            if state == "Unrecorded":
                targets = records.setdefault(key, {}).setdefault("destinations", {})
                targets.setdefault("standard-site", {}).update(uri=uri, url=reader_url(uri))
                print(f"Recovered {key} · {uri}")
        save(records)
        checks, unmatched = standard_inventory.compare(sources, records, pages, remote)
    summary = Counter(state for state, _ in checks.values())
    print(f"Standard.site · {dict(summary)}")
    detail = ("Standard.site unavailable. Remote states are unknown." if remote is None else
              f"Checked {len(remote)} public Standard.site documents. Verified means the record ID exists.")
    if talk_keys and not report:
        detail += " Sifa records unavailable. Check the comparison before publishing."
    for uri in sorted(unmatched):
        detail += f' <a href="{escape(reader_url(uri))}">Review unmatched document {escape(uri.split("/")[-1])}</a>'
    for key in sorted(records.keys() - checks.keys()):
        detail += f" Map entry without tracked source: {escape(key)}."
    counts = Counter()
    rows = []
    for key, uri, header in sources:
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
        filters = {"type": key.split("/", 1)[0]}
        check, doc_uri = checks[key]
        filters["standard-site"] = check
        if check in ("Verified", "Unrecorded"):
            cells.append(f'<a href="{escape(reader_url(doc_uri))}">{check} ↗</a>')
        else:
            cells.append(f'<span class="{check.split()[0]}">{check}</span>')
        sky = targets.get("bluesky", {})
        url = sky.get("url", "")
        filters["bluesky"] = "recorded" if url or sky.get("uri") else "missing"
        cells.append(f'<a href="{escape(url)}">Open ↗</a>' if url.startswith("https://") else "—")
        row = report.get(key)
        match = row["state"] if row else ("Unknown" if key in talk_keys else "Not applicable")
        filters["sifa"] = match
        sifa_cell = "—"
        if key in talk_keys:
            sifa_cell = f'<span class="{match.split()[0]}">{match}</span>'
            if row and match == "Review":
                sifa_cell += f'<small>Blog {escape(row["local"]["date"])}</small>'
                for event in row["deliveries"]:
                    sifa_cell += f'<small>Sifa {escape(event["date"] or "undated")} · {escape(event["title"])}</small>'
            elif match == "Local only" and talks.location_title(row["local"]):
                sifa_cell += "<small>Check title</small>"
            elif match == "Matched":
                sifa_cell = f'<a class="Matched" href="{talks.PROFILE}">Matched ↗</a>'
                if row["backlink"] is False:
                    sifa_cell += "<small>No backlink</small>"
        attrs = " ".join(f'data-{k}="{escape(v)}"' for k, v in filters.items())
        rows.append(f'<tr data-state="{state}" {attrs}><td>{escape(label)}<small>{escape(key)}</small></td>'
                    f"<td>{badge}</td><td>{cells[0]}</td><td>{cells[1]}</td><td>{sifa_cell}</td></tr>")
    local_count = len(rows)
    for event in extras:
        label = escape(event["title"] or event["event"] or "Untitled")
        info = escape(f'{event["date"] or "Undated"} · {event["event"] or ""}')
        rows.append(f'<tr hidden data-type="talks" data-sifa="Sifa only"><td>{label}<small>{info}</small></td>'
                    f'<td>—</td><td>—</td><td>—</td><td><a href="{talks.PROFILE}">Sifa only ↗</a></td></tr>')
    buttons = "".join(f'<button value="{name}">{name} {counts[name]}</button>'
                      for name in ("Draft", "Scheduled", "Unpublished", "Live", "Changed", "Missing", "Unknown"))
    options = "".join(f'<option value="{name}">{name} ({summary[name]})</option>'
                      for name in ("Verified", "Unrecorded", "Missing remotely", "Unpublished", "Check map", "Unknown", "Not applicable"))
    sifa_options = "".join(f'<option value="{name}">{name} ({sifa_counts[name]})</option>'
                           for name in ("Matched", "Review", "Local only", "Sifa only", "Unknown"))
    destinations = f"""<label>Standard.site<select data-field="standard-site">
<option value="">Any</option>{options}</select></label>
<label>Bluesky<select data-field="bluesky"><option value="">Any</option>
<option value="missing">No record</option><option value="recorded">Recorded</option></select></label>
<label>Sifa<select data-field="sifa"><option value="">Any</option>{sifa_options}</select></label>"""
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
a{color:#12695f}.filters{display:flex;gap:14px;flex-wrap:wrap;align-items:end}
label{font-size:14px;font-weight:600}select,input{display:block;padding:8px;margin-top:5px;font:16px system-ui;
border:1px solid #9baea7;border-radius:6px;color:inherit;background:white}
.filters button{margin:0}#count{display:block;margin:14px 0;font-weight:600}
button,td span{display:inline-block;padding:6px 10px;border:0;border-radius:6px;background:#eae9e2}
button{cursor:pointer;margin:0 5px 12px 0;font:inherit}
button[aria-pressed=true]{background:#244c48;color:white}
.Live,.Matched{background:#d6efdd;color:#195635}.Changed,.Unpublished,.Review,.Local{background:#ffedbf;color:#764400}
.Missing{color:#902d20;background:#ffdfd8}.Scheduled{background:#deecfc;color:#254575}
</style>
<h1>Syndication inventory</h1>""" + f"""<p>{message} · {stamp}</p>
<p>Website compares local posts with the deployed build. Bluesky links are local records.</p>
<p>{detail}</p>
<div><button value="" aria-pressed="true">All {local_count}</button>{buttons}</div>""" + """
<div class="filters">
<label>Content type<select data-field="type"><option value="">All types</option>
<option value="blog">Blog posts</option><option value="microblog">Microblogs</option>
<option value="talks">Talks</option><option value="shows">Shows</option></select></label>
""" + destinations + """
<label>Search<input type="search" placeholder="Title, path or state"></label>
<button id="reset">Clear filters</button></div>
<output id="count"></output>
<table><thead><tr><th>Post</th><th>Website</th><th>Standard.site</th><th>Bluesky</th><th>Sifa</th></tr></thead>
<tbody>""" + "".join(rows) + """</tbody></table>
<script>
const input=document.querySelector('input'), buttons=document.querySelectorAll('button[value]')
const sifa=document.querySelector('[data-field="sifa"]')
const selects=document.querySelectorAll('select'), rows=document.querySelectorAll('tbody tr')
let state=''
function filter(){
  const query=input.value.toLowerCase().trim()
  const counts={ '':0 }
  let visible=0
  for(const row of rows){
    const matches=(row.dataset.sifa!=='Sifa only' || sifa.value==='Sifa only') && Array.from(selects).every(s=>!s.value || row.getAttribute('data-'+s.dataset.field)===s.value)
      && row.textContent.toLowerCase().includes(query)
    const status=row.dataset.state || "Remote"
    if(matches){
      counts['']++
      counts[status]=(counts[status]||0)+1
    }
    row.hidden=!matches || !!state && status!==state
    if(!row.hidden) visible++
  }
  for(const button of buttons){
    button.setAttribute('aria-pressed',String(state===button.value))
    button.textContent=(button.value||'All')+' '+(counts[button.value]||0)
  }
  document.querySelector('#count').textContent=sifa.value==='Sifa only' ? visible+' Sifa-only deliveries' : visible+' of '+document.querySelectorAll('tbody tr[data-state]').length+' posts'
}
input.oninput=filter
for(const select of selects) select.onchange=filter
sifa.onchange=()=>{
  if(sifa.value==='Sifa only'){
    state=''
    for(const select of selects) if(select!==sifa) select.value=''
  }
  filter()
}
for(const button of buttons) button.onclick=()=>{state=button.value; filter()}
document.querySelector('#reset').onclick=()=>{
  state=input.value=''
  for(const select of selects) select.value=''
  filter()
}
filter()
</script></html>""")
    print(message)
    print(f"{local_count} sources · {dict(counts)} · {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import", help="Import existing delivery references")
    commands.add_parser("status", help="Refresh the local dashboard")
    commands.add_parser("reconcile", help="Recover unambiguous map entries")
    publish = commands.add_parser("publish", help="Publish one live post to one destination")
    publish.add_argument("--post", required=True, help="Tracked Markdown path under content/blog, microblog, shows or talks")
    publish.add_argument("--to", required=True, choices=["standard-site", "bluesky", "sifa"],
                         help="Sifa accepts talks only. Standard.site accepts blog posts and shows.")
    publish.add_argument("--preview", "--dry-run", action="store_true", help="Show the proposed action without writing")
    restore = commands.add_parser("restore", help="Restore missing Standard.site blog records")
    restore.add_argument("--year", required=True, type=int, help="Blog publication year")
    restore.add_argument("--preview", "--dry-run", action="store_true",
                         help="Check eligibility without signing in or writing")
    args = parser.parse_args()
    if args.command == "import":
        import_links()
    elif args.command == "publish":
        from post_publish import run
        try:
            key = Path(args.post).as_posix().removeprefix("content/")
            if not key.startswith(POST_PREFIXES) or key not in {s[0] for s in inventory()}:
                publish.error("Select a tracked Markdown post under content/blog, microblog, shows or talks.")
            records = load()
            receipt = run(key, args.to, args.preview, records)
            if receipt:
                if load() != records:
                    raise click.ClickException("Map changed during publication. Rerun to recover the delivery.")
                uri = receipt["uri"]
                if args.to == "standard-site":
                    receipt["url"] = reader_url(uri)
                targets = records.setdefault(key, {}).setdefault("destinations", {})
                if targets.get(args.to) != receipt:
                    targets[args.to] = receipt
                    save(records)
                print(receipt["url"])
        except (click.ClickException, ValueError, OSError, yaml.YAMLError, subprocess.CalledProcessError) as error:
            parser.exit(1, f"Publish stopped: {error}\n")
        except (click.Abort, KeyboardInterrupt):
            parser.exit(1, "Publish cancelled.\n")
    elif args.command == "restore":
        from standard_restore import run
        if not 1000 <= args.year <= 9999:
            restore.error("Use a four-digit year.")
        try:
            run(args.year, args.preview, list(inventory()), load())
        except (click.ClickException, ValueError, OSError) as error:
            parser.exit(1, f"Restore stopped: {error}\n")
        except (click.Abort, KeyboardInterrupt):
            parser.exit(1, "Restore cancelled.\n")
    else:
        status(reconcile=args.command == "reconcile")


if __name__ == "__main__":
    main()
