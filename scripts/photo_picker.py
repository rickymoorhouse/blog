"""Local-only command builder shared by the inventory and photo previews."""
from html import escape
from pathlib import Path
import shlex

import publication_state as pub


def picker(key, local, selected=None, overrides=None, *, bluesky=False):
    destination = "bluesky" if bluesky else "grain"
    collage = local.get("collage_url") if bluesky else None
    if bluesky:
        if "collage_url" in local and not collage:
            return "<small>Live collage unavailable.</small>"
        name = Path(collage).name if collage else local["featured"]
        if not collage and (not isinstance(name, str) or name not in local["files"]
                            or Path(name).suffix.lower() not in (".jpg", ".jpeg")):
            return "<small>Set featured to a bundle JPEG for Bluesky.</small>"
        selected = [name]
    folder = (pub.ROOT / "content" / key).parent
    names = selected if selected is not None else [i["source"] for i in local["receipt"].get("items", [])]
    cards = []
    for name in (selected if bluesky else local["files"]):
        if Path(name).suffix.lower() not in (".jpg", ".jpeg"):
            continue
        rank = names.index(name) + 1 if name in names else 0
        alt = (overrides or {}).get(name, local["annotations"].get(name, ""))
        url = escape(collage or (folder / name).as_uri())
        cards.append(f'<section data-name="{escape(name)}" data-rank="{rank}">'
                     f'<a href="{url}" target="_blank" rel="noopener">{escape(name)}</a>'
                     f'<button type="button"><img loading="lazy" src="{url}" alt="{escape(name)}"><span></span></button>'
                     f'<label>Alt text<textarea rows="3">{escape(alt)}</textarea></label></section>')
    if not cards:
        return ""
    cover = "collage" if collage else "featured photo"
    instructions = (f"Only the {cover} will be posted." if bluesky else
                    "Select JPEGs in gallery order. Deselect and reselect to move a photo to the end.")
    base = f"venv/bin/python scripts/syndication.py publish --to {destination} --post " + shlex.quote("content/" + key)
    publish = '<button>Copy publish command</button>' if not local["receipt"] else '<button style="display:none"></button> Saved delivery · preview only'
    trigger = f"Bluesky · {cover}" if bluesky else "Choose Grain photos"
    return (f'<button class="pick-photo">{trigger}</button><dialog class="picker" data-base="{escape(base)}" data-service="{destination}">'
            '<form method="dialog"><button>Close</button></form>'
            f'<h2>{escape(local["title"])}</h2><p>{instructions}</p>'
            '<div class="bundle">' + "".join(cards) + '</div>'
            '<div class="commands"><strong></strong><textarea readonly rows="4" aria-label="Preview command"></textarea>'
            f'<button>Copy preview command</button> {publish} '
            '<output aria-live="polite"></output></div></dialog>')


ASSETS = r"""
<style>
.picker{width:min(92vw,1000px);color:#183b38;border:0;border-radius:12px;background:#f8f7f2}
.picker::backdrop{background:#102322bf}.picker form{float:right}
.bundle{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr));gap:16px}
.bundle section{overflow-wrap:anywhere}.bundle a{color:inherit;font-size:14px}
.picker button,.pick-photo{font:inherit;cursor:pointer;padding:8px;border:0;border-radius:6px;margin:5px 4px 5px 0}
.bundle button,.picker textarea{display:block;width:100%;box-sizing:border-box}
.bundle img{display:block;width:100%;height:145px;object-fit:contain;margin-bottom:6px}
.bundle button[aria-pressed=true],.commands button:enabled{background:#244c48;color:white}
.commands{position:sticky;bottom:0;background:#f8f7f2;padding-top:10px;border-top:1px solid #ccc;margin-top:12px}
.commands textarea{margin-top:6px}
</style>
<script>
for(const trigger of document.querySelectorAll('.pick-photo')){
  const dialog=trigger.nextElementSibling
  trigger.onclick=()=>dialog.showModal()
  const featured=dialog.dataset.service==='bluesky'
  const cards=[...dialog.querySelectorAll('section')]
  const chosen=cards.filter(c=>+c.dataset.rank).sort((a,b)=>a.dataset.rank-b.dataset.rank)
  const [preview,publish]=dialog.querySelectorAll('.commands button')
  const command=dialog.querySelector('.commands textarea'), status=dialog.querySelector('output')
  const alt=c=>c.querySelector('textarea').value.trim()
  const quote=s=>"'"+s.replaceAll("'", "'\"'\"'")+"'"
  let publishCommand
  function update(){
    for(const card of cards){
      const rank=chosen.indexOf(card)+1
      card.querySelector('button').setAttribute('aria-pressed',String(!!rank))
      card.querySelector('span').textContent=featured?'Featured':rank?'Selected · '+rank:'Select'
    }
    const missing=chosen.filter(c=>!alt(c)).length
    dialog.querySelector('strong').textContent=chosen.length+' selected · '+missing+' missing alt text'
    const args=chosen.map(c=>(featured?'':' --image='+quote(c.dataset.name))+' --alt='+quote(alt(c)))
    publishCommand=dialog.dataset.base+args.join('')
    command.value=chosen.length?publishCommand+' --preview':''
    preview.disabled=!chosen.length
    publish.disabled=preview.disabled||!!missing
    status.textContent=''
  }
  for(const card of cards){
    if(featured) card.querySelector('button').disabled=true
    card.querySelector('button').onclick=()=>{
      const index=chosen.indexOf(card)
      if(index<0) chosen.push(card)
      else chosen.splice(index,1)
      update()
    }
  }
  dialog.oninput=update
  for(const button of [preview,publish]) button.onclick=async()=>{
    const text=button===preview?command.value:publishCommand
    try{
      await navigator.clipboard.writeText(text)
      status.textContent=button===preview?'Preview copied':'Publish copied'
    }catch{
      window.prompt('Copy command',text)
    }
  }
  update()
}
</script>"""
