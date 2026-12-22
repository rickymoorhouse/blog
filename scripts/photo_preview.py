"""Local Grain plan only. No credentials or remote writes."""
from base64 import b64encode
from html import escape

import grain
import photo_picker
import publication_state as pub
from photo_delivery import Photo, export, selection


def plan(local, remote, names):
    receipt = local["receipt"]
    if not receipt:
        if any(grain.suggestion(local, gallery) for gallery in remote.values()):
            return "Review possible existing gallery"
        return "Create gallery"
    gallery = remote.get(receipt.get("uri"))
    if not gallery:
        return "Review missing gallery"
    state, reason = grain.compare(local, gallery)
    if state != "Matched":
        return "Review · " + reason
    if names != [item["source"] for item in receipt["items"]]:
        return "Review selection or order change"
    return "Skip · " + reason


def preview(key, requested, records, alt_text=None):
    path = pub.ROOT / "content" / key
    text = path.read_text()
    fields = {k.lower(): v for k, v in pub.source(text)[0].items()}
    files = pub.photo_files(path)
    pages = pub.deployed()
    local = grain.local_photo(key, fields, files, records.get(key, {}).get("destinations", {}), pages)
    names = selection(local, requested) if requested or local["receipt"] else []
    if isinstance(alt_text, str):
        alt_text = [alt_text]
    if alt_text is not None and len(alt_text) != len(names):
        raise ValueError("Supply one --alt per --image in order, or omit all --alt options")
    overrides = dict(zip(names, alt_text or []))
    state = pub.state(key, text, pages, files=files)
    if state == "Live":
        state = pub.verify(pages[pub.digest(key)])
    remote = grain.galleries()
    action = plan(local, remote, names)
    gallery = remote.get(local["receipt"].get("uri"))
    title = gallery["title"] if gallery else local["title"]
    canonical = pub.SITE + pages[pub.digest(key)]["url"] if local["url"] else ""
    copy = gallery["description"] if gallery else (str(fields.get("social") or "") + "\n" + canonical).strip()
    notes = []
    if state != "Live":
        notes.append("Publication blocked until website is Live")
    if not title.strip() or len(title.encode()) > 100 or len(copy.encode()) > 1000:
        notes.append("Check title and description lengths")
    if not names:
        notes.append("Choose photos from the bundle in the HTML preview")
    existing = {i["source"]: i for i in local["receipt"].get("items", [])}
    figures, prepared = [], []
    for name in names:
        item = existing.get(name, {})
        if gallery and item.get("sourceHash") == files[name] and item.get("itemUri") in gallery["previews"]:
            url = gallery["previews"][item["itemUri"]]
            alt = gallery["alts"][item["itemUri"]]
            detail = "Existing Grain image"
        else:
            data = export(path.parent / name)
            url = "data:image/jpeg;base64," + b64encode(data).decode()
            alt = overrides.get(name, local["annotations"].get(name, "")).strip()
            prepared.append(Photo(name, files[name], data, alt))
            detail = f"Proposed JPEG · {len(data):,} bytes · metadata stripped"
            if not alt:
                notes.append(f"Add alt text for {name}")
        figures.append(f'<figure><img src="{escape(url)}" alt="{escape(alt)}">'
                       f'<figcaption>{escape(name)} · {detail}<br>Alt text · {escape(alt or "Missing")}</figcaption></figure>')
    omitted = ", ".join(name for name in files if name not in names) or "None"
    lines = [action, f"Website · {state}", canonical or "Canonical URL unverified",
             "Selected · " + ", ".join(names), "Excluded · " + omitted, *notes]
    output = pub.ROOT / ".preview" / "grain" / (path.parent.name + ".html")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text('<!doctype html><meta charset="utf-8"><title>Grain preview</title>'
                      '<style>body{max-width:980px;margin:3% auto;background:#f8f7f2;color:#183b38;font:16px system-ui}'
                      'main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:20px}'
                      'figure{margin:0}img{width:100%;height:320px;object-fit:contain}pre{white-space:pre-wrap}</style>'
                      '<strong>Grain · Read-only preview</strong><h1>' + escape(title) + '</h1><pre>'
                      + escape("\n".join(lines)) + '</pre><h2>Description</h2><pre>' + escape(copy)
                      + '</pre>' + photo_picker.picker(key, local, names, overrides) + '<main>' + "".join(figures) + '</main>' + photo_picker.ASSETS)
    print(*lines, output, sep="\n")
    print(f"Title · {title}\nDescription · {copy}")
    for photo in prepared:
        print(f"{photo.name} · Alt · {photo.alt} · JPEG · {len(photo.data):,} bytes · metadata stripped")
    return action, notes, prepared, title, copy, canonical
