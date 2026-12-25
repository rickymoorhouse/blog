'use strict'
const $=s=>document.querySelector(s), note=$('form textarea'), sky=$('#sky'), button=$('button[type=submit]'), statusLine=$('#status')
const form=$('form'), composer=$('#composer'), types=[...document.querySelectorAll('[data-kind]')]
const fields={photo:['alt'],book:['bookTitle','author','bookURL','rating'],place:['place','map'],link:['url','label']}
const placeholders={photo:'Add a caption (optional)',link:'Why share this link? (optional)',book:'What did you think? (optional)',place:'What’s happening here? (optional)'}
const uid=()=>crypto.randomUUID().replaceAll('-','')
let kind='', media='', timer, id=localStorage.quickId||uid(), trackingVersion=0
function attachment(){
 if(!kind)return null
 const a={kind}
 for(const key of fields[kind])a[key]=$('#'+key).value.trim()
 if(kind==='photo')a.media=media
 return a
}
function remember(){
 try{
  localStorage.quickDraft=note.value
  localStorage.quickFields=JSON.stringify(attachment())
  $('#hint').textContent=(note.value||kind)?'Draft saved on this device':''
 }catch{$('#hint').textContent='Device storage full. Save a private draft before leaving.'}
}
function resetSharing(){
 sky.checked=$('#dry').checked=false
 updateButton()
}
function updateButton(){
 button.textContent=kind==='book'?($('#dry').checked?'Dry run':'Log book'):sky.checked?'Post to both':'Post to blog'
}
function selectKind(next){
 kind=Object.hasOwn(fields,next)?next:''
 for(const b of types)b.setAttribute('aria-pressed',String(b.dataset.kind===kind))
 for(const pane of document.querySelectorAll('[data-pane]'))pane.hidden=pane.disabled=pane.dataset.pane!==kind
 $('#share').hidden=kind==='book'
 $('#local-only').hidden=kind!=='book'
 note.placeholder=placeholders[kind]||'What’s on your mind?'
 note.required=!kind
 resetSharing()
 remember()
}
function restoreComposer(text,a){
 form.reset()
 note.value=text
 media=a?.media||''
 $('#preview').hidden=!media
 if(media)$('#preview').src=mediaURL()
 if(a&&Object.hasOwn(fields,a.kind))for(const k of fields[a.kind])$('#'+k).value=a[k]||''
 selectKind(a?.kind)
}
function mediaURL(){return media.startsWith('data:image/jpeg;base64,')?media:'/quick/media/'+encodeURIComponent(media)}
let savedFields
try{savedFields=JSON.parse(localStorage.quickFields||'null')}catch{}
restoreComposer(localStorage.quickDraft||'',savedFields)
if(location.search==='?book'&&!kind&&!note.value)selectKind('book')
for(const b of types)b.onclick=()=>selectKind(kind===b.dataset.kind?'':b.dataset.kind)
form.oninput=remember
sky.onchange=$('#dry').onchange=updateButton
addEventListener('pageshow',resetSharing)
$('#file').onchange=async e=>{
 const file=e.target.files[0]
 if(!file)return
 composer.disabled=true
 try{
  const img=await createImageBitmap(file)
  const scale=Math.min(1,1920/Math.max(img.width,img.height))
  const canvas=document.createElement('canvas')
  canvas.width=Math.max(1,Math.round(img.width*scale));canvas.height=Math.max(1,Math.round(img.height*scale))
  const ctx=canvas.getContext('2d')
  ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(img,0,0,canvas.width,canvas.height)
  img.close()
  media=canvas.toDataURL('image/jpeg',.87)
  $('#preview').src=media;$('#preview').hidden=false
  $('#alt').value=''
  remember()
 }catch{statusLine.textContent='Cannot open that photo. Try a JPEG or PNG.'}
 finally{composer.disabled=false;e.target.value=''}
}
async function storePhoto(){
 if(!media.startsWith('data:'))return
 const bytes=Uint8Array.from(atob(media.split(',')[1]),x=>x.charCodeAt(0))
 const res=await fetch('/quick/media',{method:'POST',headers:{'Content-Type':'image/jpeg'},body:bytes})
 if(!res.ok)throw Error(await res.text())
 media=(await res.json()).media
 remember()
}
function urlFor(value){
 const url=new URL(value)
 if(!['https:','http:'].includes(url.protocol))throw Error('Use an http or https address.')
 return url.href.replaceAll('(','%28').replaceAll(')','%29')
}
function linked(label,url){
 return '['+label.replaceAll('[','(').replaceAll(']',')')+']('+urlFor(url)+')'
}
function compose(text,a){
 let line=''
 if(a?.kind==='link')line=a.label?linked(a.label,a.url):urlFor(a.url)
 if(a?.kind==='place')line='📍 '+linked(a.place,a.map||'https://www.openstreetmap.org/search?query='+encodeURIComponent(a.place))
 return [text,line].filter(Boolean).join('\n\n')
}
function stopTracking(){clearTimeout(timer);trackingVersion++}
async function track(key,version=trackingVersion){
 try{
  const r=await fetch('/quick/status/'+key)
  if(!r.ok)throw Error()
  const j=await r.json()
  if(version!==trackingVersion)return
  statusLine.textContent=j.Status
  if(j.Done){window.refresh?.();return}
 }catch{if(version!==trackingVersion)return;statusLine.textContent='Waiting to reconnect to Aerie…'}
 timer=setTimeout(()=>track(key,version),10000)
}
if(localStorage.quickLast)track(localStorage.quickLast)
async function send(stage){
 if(composer.disabled)return
 const text=note.value.trim()
 if(!kind&&!text){note.focus();return}
 if(!stage&&kind==='photo'&&!media){statusLine.textContent='Choose a photo first.';return}
 stopTracking()
 composer.disabled=true
 statusLine.textContent='Saving…'
 try{
  if(kind==='photo')await storePhoto()
  const a=attachment()
  if(stage){
   const title=text||a?.bookTitle||a?.place||a?.label||a?.url||a?.alt||(media&&kind==='photo'?'Photo':'')
   if(!title)throw Error('Add a note or details first.')
   if(a&&!text)a.fallback=title
   await save({title,note:'',stage,attachment:a})
   statusLine.textContent=stage+' saved privately in Editorial.'
  }else if(kind==='book'){
   if(!a.bookTitle||!a.author)throw Error('Enter the title and author.')
   const body={type:'book',values:{title:a.bookTitle,author:a.author,link:a.bookURL?urlFor(a.bookURL):''},dryrun:$('#dry').checked,text:['★'.repeat(Number(a.rating)),text].filter(Boolean).join(' ')}
   const res=await fetch('/blog/post/template',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
   const message=await res.text()
   if(!res.ok)throw Error(message)
   statusLine.textContent=message
   refresh()
  }else{
   const body={id,text:compose(text,a),bluesky:sky.checked}
   if(kind==='photo')Object.assign(body,{media,alt:a.alt})
   localStorage.quickId=id
   const j=await request('post',body)
   localStorage.quickLast=j.id
   track(j.id);refresh()
  }
  delete localStorage.quickId;id=uid()
  restoreComposer('',null)
 }catch(err){
  if(err.conflict){localStorage.quickLast=id;delete localStorage.quickId;id=uid()}
  statusLine.textContent=err.message||'Check publication status before retrying.'}
 finally{composer.disabled=false}
}
form.onsubmit=e=>{e.preventDefault();send()}
$('#idea').onclick=()=>send('Idea')
$('#draft').onclick=()=>send('Draft')
