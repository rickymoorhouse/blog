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
import bluesky_inventory
import grain
from photo_delivery import collage_url
import photo_picker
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
        if uri or key.startswith(POST_PREFIXES + ("photos/",)):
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


def photo_report(sources, records, pages):
    photos = {}
    for key, _, _ in sources:
        if not key.startswith("photos/") or Path(key).name != "index.md":
            continue
        path = ROOT / "content" / key
        fields, _ = publication.source(path.read_text())
        fields = {k.lower(): v for k, v in fields.items()}
        photos[key] = grain.local_photo(key, fields, publication.photo_files(path),
                                        records.get(key, {}).get("destinations", {}), pages)
        if fields.get("collage"):
            entry = (pages or {}).get(publication.digest(key))
            try:
                photos[key]["collage_url"] = collage_url(entry) if entry else None
            except ValueError:
                photos[key]["collage_url"] = None
    if not photos:
        return {}, {}, []
    try:
        report, extras = grain.reconcile(photos, grain.galleries())
    except (click.ClickException, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Grain unavailable: {error}")
        report, extras = {key: ("Unknown", []) for key in photos}, []
    return photos, report, extras


def gallery_label(gallery):
    return escape(f'{gallery["title"]} · {gallery["date"]} · {len(gallery["items"])} images')


def filmstrip(key, photo):
    folder = (ROOT / "content" / key).parent
    links = []
    for name in photo["files"]:
        url = escape((folder / name).as_uri())
        links.append(f'<a href="{url}"><img loading="lazy" src="{url}" alt="">{escape(name)}</a>')
    return (f'<details><summary>{len(links)} image{"s" if len(links) != 1 else ""} · {photo["date"]}</summary>'
            + '<div class="strip">' + "".join(links) + '</div></details>')


def comparison_panel(title, images):
    choices = "".join(
        f'<button type="button" data-src="{escape(url)}" aria-pressed="false">'
        f'<img alt="">{escape(label)}</button>' for label, url in images)
    return (f'<section><strong>{title}</strong><img class="large" alt="">'
            '<a target="_blank" rel="noopener noreferrer"></a>'
            f'<div class="choices">{choices}</div></section>')


def comparison(gallery, key=None, photo=None):
    if not gallery["items"]:
        return "<small>Empty gallery</small>"
    panels = ""
    if photo:
        folder = (ROOT / "content" / key).parent
        panels = comparison_panel(f'Blog · {escape(photo["title"])} · {len(photo["files"])} images',
                                  [(name, (folder / name).as_uri()) for name in photo["files"]])
    panels += comparison_panel("Grain · " + gallery_label(gallery), [
        (f"Grain {n}", gallery["previews"][item["itemUri"]])
        for n, item in enumerate(gallery["items"], 1)])
    action = "Compare photos" if photo else "View photos"
    return (f'<button class="compare">{action}</button><dialog aria-label="{action}">'
            '<form method="dialog"><button>Close</button></form>'
            '<p>Select each image independently. Gallery order may differ.</p>'
            f'<div class="panels">{panels}</div></dialog>')


def dashboard_date(header):
    try:
        fields = {k.lower(): v for k, v in yaml.safe_load(header.removesuffix("\n---")).items()}
        value = fields.get("publishdate") or fields.get("date")
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except (yaml.YAMLError, AttributeError, ValueError, TypeError):
        return datetime.min.replace(tzinfo=timezone.utc), "Undated"
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp, stamp.date().isoformat()


def status(reconcile=False):
    records = load()
    pages = publication.deployed()
    seen = publication.history(pages)
    sources = list(inventory())
    dates = {key: dashboard_date(header) for key, _, header in sources}
    sources.sort(key=lambda source: (dates[source[0]][0], source[0]), reverse=True)
    photos, grain_report, grain_extras = photo_report(sources, records, pages)
    grain_counts = Counter(state for state, _ in grain_report.values())
    grain_counts["Grain only"] = len(grain_extras)
    print(f"Grain · {dict(grain_counts)}")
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
    sky_remote = bluesky_inventory.scan()
    sky_report = bluesky_inventory.compare(sources, records, pages, checks, sky_remote)
    sky_counts = Counter(state for state, _ in sky_report.values())
    print(f"Bluesky · {dict(sky_counts)}")
    summary = Counter(state for state, _ in checks.values())
    print(f"Standard.site · {dict(summary)}")
    detail = ("Standard.site unavailable. Remote states are unknown." if remote is None else
              f"Checked {len(remote)} public Standard.site documents. Verified means the record ID exists.")
    detail += (" Bluesky scan incomplete. No associations changed." if sky_remote is None else
               f" Checked {len(sky_remote)} public Bluesky posts. Unrecorded links are suggestions only.")
    if photos:
        detail += " Grain is read-only. Review suggestions are unconfirmed."
        if grain_counts["Unknown"]:
            detail += " Grain scan incomplete."
        if pages and not any("images" in entry for entry in pages.values()):
            detail += " Photo tracking awaits deployment."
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
        title = re.search(r"^title: +(.+)$", header, re.M | re.I)
        label = title[1].strip("\"'") if title else Path(key).stem
        photo = photos.get(key)
        state = publication.state(key, (ROOT / "content" / key).read_text(), pages, seen,
                                  photo["files"] if photo else None)
        counts[state] += 1
        entry = (pages or {}).get(publication.digest(key))
        badge = f'<span class="{state}">{state}</span>'
        if state == "External":
            link = next(v for k, v in yaml.safe_load(header).items() if k.lower() == "link")
            if link.startswith("https://"):
                badge = f'<a href="{escape(link)}">{badge} ↗</a>'
        elif entry:
            badge = f'<a href="{escape(publication.SITE + entry["url"])}">{badge}</a>'
        cells = []
        filters = {"type": key.split("/", 1)[0]}
        check, doc_uri = checks[key]
        filters["standard-site"] = check
        if check in ("Verified", "Unrecorded"):
            cells.append(f'<a href="{escape(reader_url(doc_uri))}">{check} ↗</a>')
        else:
            cells.append(f'<span class="{check.split()[0]}">{check}</span>')
        sky_state, candidates = sky_report[key]
        filters["bluesky"] = sky_state
        sky_cell = f'<span class="{sky_state.split()[0]}">{sky_state}</span>'
        for candidate, reason in sorted(candidates.items(), reverse=True):
            did, _, rkey = candidate.split("/")[2:]
            url = f"https://bsky.app/profile/{did}/post/{rkey}"
            sky_cell += f'<small><a href="{escape(url)}">{escape(reason)} ↗</a></small>'
        saved_url = targets.get("bluesky", {}).get("url", "")
        if not candidates and saved_url.startswith("https://bsky.app/"):
            sky_cell += f'<small><a href="{escape(saved_url)}">Saved link ↗</a></small>'
        if photo:
            sky_local = dict(photo, receipt=targets.get("bluesky", {}))
            sky_cell += photo_picker.picker(key, sky_local, bluesky=True)
        cells.append(sky_cell)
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
        grain_state, galleries = grain_report.get(key, ("Not applicable", []))
        filters["grain"] = grain_state
        grain_cell = "—"
        strip = ""
        if photo:
            label = photo["title"] or label
            strip = filmstrip(key, photo)
            grain_cell = f'<span class="{grain_state.split()[0]}">{grain_state}</span>'
            grain_cell += photo_picker.picker(key, photo)
            if grain_state == "Review" and (not galleries or photo["receipt"] and
                    all(g["uri"] != photo["receipt"].get("uri") for g, _ in galleries)):
                grain_cell += "<small>Missing mapped gallery</small>"
            for gallery, reason in galleries:
                grain_cell += f'<small>{gallery_label(gallery)}<br>{escape(reason)}</small>'
                receipt = photo["receipt"]
                if receipt.get("uri") == gallery["uri"] and receipt.get("url", "").startswith("https://grain.social/"):
                    grain_cell += f'<small><a href="{escape(receipt["url"])}">View on Grain ↗</a></small>'
                grain_cell += comparison(gallery, key, photo)
        attrs = " ".join(f'data-{k}="{escape(v)}"' for k, v in filters.items())
        rows.append(f'<tr data-state="{state}" {attrs}><td>{escape(label)}<small>{dates[key][1]} · {escape(key)}</small>{strip}</td>'
                    f"<td>{badge}</td><td>{cells[0]}</td><td>{cells[1]}</td><td>{sifa_cell}</td><td>{grain_cell}</td></tr>")
    local_count = len(rows)
    for event in sorted(extras, key=lambda event: event["date"] or "", reverse=True):
        label = escape(event["title"] or event["event"] or "Untitled")
        info = escape(f'{event["date"] or "Undated"} · {event["event"] or ""}')
        rows.append(f'<tr hidden data-type="talks" data-sifa="Sifa only"><td>{label}<small>{info}</small></td>'
                    f'<td>—</td><td>—</td><td>—</td><td><a href="{talks.PROFILE}">Sifa only ↗</a></td><td>—</td></tr>')
    for gallery in sorted(grain_extras, key=lambda gallery: gallery["date"], reverse=True):
        rows.append(f'<tr hidden data-type="photos" data-grain="Grain only"><td>{gallery_label(gallery)}'
                    f'<small>{escape(gallery["uri"])}</small></td><td>—</td><td>—</td><td>—</td><td>—</td>'
                    f'<td>Grain only{comparison(gallery)}</td></tr>')
    grain_options = "".join(f'<option value="{name}">{name} ({grain_counts[name]})</option>'
                            for name in ("Matched", "Review", "Local only", "Grain only", "Changed", "Unknown"))
    buttons = "".join(f'<button value="{name}">{name} {counts[name]}</button>'
                      for name in ("Draft", "Scheduled", "Unpublished", "Live", "Changed", "Missing", "Unknown", "External"))
    options = "".join(f'<option value="{name}">{name} ({summary[name]})</option>'
                      for name in ("Verified", "Unrecorded", "Missing remotely", "Unpublished", "Check map", "Unknown", "Not applicable"))
    sifa_options = "".join(f'<option value="{name}">{name} ({sifa_counts[name]})</option>'
                           for name in ("Matched", "Review", "Local only", "Sifa only", "Unknown"))
    sky_options = "".join(f'<option value="{name}">{name} ({sky_counts[name]})</option>'
                          for name in bluesky_inventory.STATES)
    destinations = f"""<label>Standard.site<select data-field="standard-site">
<option value="">Any</option>{options}</select></label>
<label>Bluesky<select data-field="bluesky"><option value="">Any</option>
{sky_options}</select></label>
<label>Sifa<select data-field="sifa"><option value="">Any</option>{sifa_options}</select></label>
<label>Grain<select data-field="grain"><option value="">Any</option>{grain_options}</select></label>"""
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
.Live,.Matched{background:#d6efdd;color:#195635}.Unrecorded,.Changed,.Unpublished,.Review,.Local{background:#ffedbf;color:#764400}
.Missing{color:#902d20;background:#ffdfd8}.Scheduled{background:#deecfc;color:#254575}
td:first-child{overflow-wrap:anywhere}summary{cursor:pointer;margin-top:6px}
.strip{display:flex;flex-wrap:wrap;gap:8px;max-width:380px}
.strip a{width:115px;font-size:12px}.strip img{width:100%;height:95px;object-fit:contain;display:block}
.compare{display:block;background:#244c48;color:white;margin:8px 0;font-size:14px}
dialog{width:min(92vw,1200px);color:inherit;border:none;border-radius:12px;background:#f8f7f2}
dialog::backdrop{background:#102322bf}dialog form{float:right}
.panels{clear:both;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:16px}
.large{display:block;width:100%;height:46vh;object-fit:contain;background:#182625;color:white;margin:8px 0}
.choices{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(84px,100%),1fr));gap:6px;margin-top:12px}
.choices button{padding:4px;margin:0;font-size:12px;overflow-wrap:anywhere}
.choices img{display:block;width:100%;height:76px;object-fit:contain;margin-bottom:4px}
</style>
<h1>Syndication inventory</h1>""" + f"""<p>{message} · {stamp}</p>
<p>Website compares local posts with the deployed build. Bluesky comparisons are read-only.</p>
<p>{detail}</p>
<div><button value="" aria-pressed="true">All {local_count}</button>{buttons}</div>""" + """
<div class="filters">
<label>Content type<select data-field="type"><option value="">All types</option>
<option value="blog">Blog posts</option><option value="microblog">Microblogs</option>
<option value="talks">Talks</option><option value="shows">Shows</option><option value="photos">Photos</option></select></label>
""" + destinations + """
<label>Search<input type="search" placeholder="Title, path or state"></label>
<button id="reset">Clear filters</button></div>
<output id="count"></output>
<table><thead><tr><th>Post · newest first</th><th>Website</th><th>Standard.site</th><th>Bluesky</th><th>Sifa</th><th>Grain</th></tr></thead>
<tbody>""" + "".join(rows) + """</tbody></table>""" + photo_picker.ASSETS + """
<script>
for(const trigger of document.querySelectorAll('.compare')){
  const dialog=trigger.nextElementSibling
  trigger.onclick=()=>{
    dialog.showModal()
    for(const panel of dialog.querySelectorAll('section')){
      const preview=panel.querySelector('.large'), link=panel.querySelector('a')
      const choices=panel.querySelectorAll('button')
      if(link.hasAttribute('href')) continue
      preview.onerror=()=>{preview.alt='Preview unavailable. Open the image below.'}
      for(const choice of choices){
        choice.querySelector('img').src=choice.dataset.src
        choice.onclick=()=>{
          for(const item of choices) item.setAttribute('aria-pressed',String(item===choice))
          preview.alt=choice.textContent
          preview.src=link.href=choice.dataset.src
          link.textContent=choice.textContent+' ↗'
        }
      }
      choices[0].click()
    }
  }
}
const input=document.querySelector('input'), buttons=document.querySelectorAll('button[value]')
const sifa=document.querySelector('[data-field="sifa"]')
const grain=document.querySelector('[data-field="grain"]')
const selects=document.querySelectorAll('select'), rows=document.querySelectorAll('tbody tr')
let state=''
function filter(){
  const query=input.value.toLowerCase().trim()
  const counts={ '':0 }
  let visible=0
  for(const row of rows){
    const matches=(row.dataset.grain!=='Grain only' || grain.value==='Grain only')
      && (row.dataset.sifa!=='Sifa only' || sifa.value==='Sifa only') && Array.from(selects).every(s=>!s.value || row.getAttribute('data-'+s.dataset.field)===s.value)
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
  document.querySelector('#count').textContent=grain.value==='Grain only' ? visible+' Grain-only galleries' : sifa.value==='Sifa only' ? visible+' Sifa-only deliveries' : visible+' of '+document.querySelectorAll('tbody tr[data-state]').length+' posts'
}
input.oninput=filter
for(const select of selects) select.onchange=filter
for(const service of [sifa,grain]) service.onchange=()=>{
  if(['Sifa only','Grain only'].includes(service.value)){
    state=''
    for(const select of selects) if(select!==service) select.value=''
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
    publish.add_argument("--post", required=True, help="Tracked Markdown path under content/blog, microblog, shows, talks or photos")
    publish.add_argument("--to", required=True, choices=["standard-site", "bluesky", "sifa", "grain"],
                         help="Grain creates ordered photo galleries. Sifa accepts talks only. Standard.site accepts blog posts and shows.")
    publish.add_argument("--alt", action="append", help="Alt text for the Bluesky featured image or each Grain photo in order")
    publish.add_argument("--image", action="append", help="Grain filename, repeat in gallery order")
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
            records = load()
            photo_post = args.to == "grain" or (args.to == "bluesky" and key.startswith("photos/"))
            if photo_post:
                if not key.startswith("photos/") or Path(key).name != "index.md" or key not in {s[0] for s in inventory()}:
                    publish.error("Select a tracked content/photos bundle index.md")
                if args.to == "bluesky":
                    if args.image or len(args.alt or []) > 1:
                        publish.error("Bluesky uses the collage or featured photo and accepts one --alt")
                    import bluesky_photo as adapter
                else:
                    import grain_publish as adapter
                receipt = adapter.run(key, args.image, args.alt, args.preview, records, load)
            else:
                if args.image or args.alt is not None:
                    publish.error("Photo options require a photo bundle and Grain or Bluesky")
                if not key.startswith(POST_PREFIXES) or key not in {s[0] for s in inventory()}:
                    publish.error("Select a tracked Markdown post under content/blog, microblog, shows or talks.")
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
                if photo_post:
                    adapter.pending_path(key).unlink(missing_ok=True)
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
