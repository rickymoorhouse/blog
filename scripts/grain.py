"""Read public Grain records. Suggestions never create receipts."""
from base64 import b32encode
from collections import Counter
from datetime import date
from http.client import HTTPException
import re
from urllib.parse import unquote, urlencode

from atmosphere import BLOG_DID
from bookhive_check import library, repository_server
import publication_state as publication


def collection(name):
    nsid = "social.grain." + name
    result = {}
    try:
        records = library(BLOG_DID.split("/")[2], nsid)
    except HTTPException as error:
        raise ValueError("Incomplete Grain response") from error
    for record in records:
        uri, value = record["uri"], record["value"]
        if uri in result or value["$type"] != nsid:
            raise ValueError("Duplicate or unexpected Grain record")
        result[uri] = value
    return result


def galleries():
    result = {}
    for uri, value in collection("gallery").items():
        if not isinstance(value["title"], str):
            raise ValueError("Invalid gallery title")
        links = re.findall(r"https://rickymoorhouse\.uk/[^\s<>]+", value.get("description", ""))
        links.extend(feature["uri"] for facet in value.get("facets", [])
                     for feature in facet["features"] if "uri" in feature)
        result[uri] = dict(uri=uri, title=value["title"], description=value.get("description", ""), alts={},
                           date=date.fromisoformat(value["createdAt"][:10]),
                           links={unquote(url).rstrip("/") for url in links}, items=[])
    photos = collection("photo")
    for uri, value in collection("gallery.item").items():
        photo = photos[value["item"]]
        if not isinstance(value["position"], int) or not isinstance(photo["photo"]["ref"]["$link"], str):
            raise ValueError("Invalid gallery membership")
        result[value["gallery"]]["alts"][uri] = photo.get("alt") or ""
        result[value["gallery"]]["items"].append(dict(
            itemUri=uri, photoUri=value["item"], position=value["position"],
            blobCid=photo["photo"]["ref"]["$link"]))
    did = BLOG_DID.split("/")[2]
    server = repository_server(did) if result else None
    for gallery in result.values():
        gallery["previews"] = {}
        gallery["items"].sort(key=lambda item: item["position"])
        for item in gallery["items"]:
            query = urlencode({"did": did, "cid": item["blobCid"]})
            gallery["previews"][item["itemUri"]] = f"{server}/xrpc/com.atproto.sync.getBlob?{query}"
    return result


def cid(value):
    raw = bytes.fromhex("01551220" + value)
    return "b" + b32encode(raw).decode().lower().rstrip("=")


def words(title):
    return set(re.findall(r"\w{4,}", title.casefold())) - {"photos", "from", "photo"}


def suggestion(local, gallery):
    if local["url"] in gallery["links"]:
        return "Page link"
    if any(item["blobCid"] in local["blobs"] for item in gallery["items"]):
        return "Identical image"
    if local["date"] and abs((local["date"] - gallery["date"]).days) <= 3:
        if words(local["title"]) & words(gallery["title"]):
            return "Similar title and date"


def compare(local, gallery):
    selected = local["receipt"].get("items", [])
    items = gallery["items"]
    if not selected or any(i.get("source") not in local["files"] for i in selected):
        return "Review", "Check image associations"
    if len({i["position"] for i in items}) != len(items):
        return "Review", "Ambiguous order"
    if any(i.get("sourceHash") != local["files"][i["source"]] for i in selected):
        return "Changed", "Original changed"
    if len(items) != len(selected) or any(
            saved.get(k) != value for saved, item in zip(selected, items) for k, value in item.items()):
        return "Changed", "Membership, order or image changed"
    summary = f'{len(selected)} of {len(local["files"])} photos'
    if local["receipt"].get("backlinkRequired") is False:
        if local["url"] not in gallery["links"]:
            summary += " · " + ("No backlink" if local["url"] or not gallery["links"] else "Backlink unverified")
        return "Matched", summary
    if not local["url"]:
        return "Review", "Website link unverified"
    if local["url"] not in gallery["links"]:
        return "Changed", "Missing backlink"
    return "Matched", summary


def reconcile(locals_by_key, remote):
    report, used = {}, set()
    claims = Counter(row["receipt"].get("uri") for row in locals_by_key.values())
    for key, local in locals_by_key.items():
        uri = local["receipt"].get("uri")
        if uri in remote:
            state, reason = compare(local, remote[uri])
            if claims[uri] > 1:
                state, reason = "Review", "Multiple local associations"
            matches = [(remote[uri], reason)]
        else:
            matches = [(g, reason) for g in remote.values() if not claims[g["uri"]]
                       and (reason := suggestion(local, g))]
            state = "Review" if matches or local["receipt"] else "Local only"
        used.update(g["uri"] for g, _ in matches)
        report[key] = (state, matches)
    return report, [g for uri, g in remote.items() if uri not in used]


def local_photo(key, fields, files, targets, pages):
    entry = (pages or {}).get(publication.digest(key))
    url = unquote(publication.SITE + entry["url"]).rstrip("/") if entry else None
    annotations = {i["src"]: str(i.get("alt") or "").strip() for i in fields.get("images") or []
                   if isinstance(i, dict) and i.get("src")}
    return dict(featured=fields.get("featured") or "", annotations=annotations, title=fields.get("title") or "", files=files, url=url,
                date=date.fromisoformat(str(fields["date"])[:10]) if fields.get("date") else None,
                blobs={cid(value) for value in files.values()}, receipt=targets.get("grain", {}))
