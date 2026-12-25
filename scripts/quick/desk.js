'use strict'
let data, cards=[], filter='Active', destination='bluesky', state='', query='', sequence=0
const stages=['Idea','Up next','Draft','Review','Ready','Done']
const networks={'bluesky':'Bluesky','bookhive':'BookHive · Books','standard-site':'Standard.site','grain':'Grain','sifa':'Sifa'}
const esc=value=>String(value??'').replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';')
const date=value=>value?new Date(value).toLocaleString('en-GB',{day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):'Unavailable'
const muted=s=>'<small>'+esc(s)+'</small>'
const pill=(s,w=false)=>'<span class="pill '+(w?'warn':'')+'">'+esc(s)+'</span>'
const row=(title,detail='',right='')=>'<div class="row"><div>'+title+muted(detail)+'</div>'+right+'</div>'
const panel=(title,body,extra='')=>'<section><div class="bar"><h2>'+title+'</h2>'+extra+'</div>'+body+'</section>'
const link=(title,page)=>'<a href="#'+page+'">'+esc(title)+'</a>'
const heading=title=>'<div class="bar"><h1>'+title+'</h1><button onclick="refresh()">Refresh</button></div>'
const option=(s,current,label=s)=>'<option value="'+esc(s)+'" '+(s===current?'selected':'')+'>'+esc(label)+'</option>'
const active=()=>location.hash.slice(1)||'home'
const matching=text=>text.toLocaleLowerCase().includes(query.toLocaleLowerCase())
const search=()=>'<input type="search" placeholder="Search" aria-label="Search list" value="'+esc(query)+'" oninput="query=this.value;renderList()">'
const scheduledCard=c=>c.source&&data?.scheduled.find(r=>r.source===c.source)
const publishedURL=c=>c.source&&data?.published?.[c.source]
function editorialStage(c){
 if(c.stage==='Done')return 'Done'
 if(scheduledCard(c))return 'Scheduled'
 if(publishedURL(c))return 'Published'
 return c.stage
}
const cardRow=c=>row('<button class="link" data-edit="'+esc(c.id)+'">'+esc(c.title)+'</button>',c.note?c.note.slice(0,140)+(c.note.length>140?'…':''):c.category==='Private'||c.category===c.stage?'':c.category,active()==='editorial'?pill(editorialStage(c)):'')
const recent=n=>data.live?data.recent.slice(0,n).map(p=>row('<a target="_blank" rel="noopener" href="'+esc(p.url)+'">'+esc(p.title)+'</a>',p.date.slice(0,10)+' · '+p.source.split('/')[0])).join('')||muted('No recent entries.'):muted('Live inventory unavailable. Try refreshing.')
function pending(){
 return data.queue.filter(j=>!j.done||j.errors>=5)
}
let books, bookLoading=false, bookError=''
async function loadBooks(){
 if(bookLoading)return
 bookLoading=true;bookError=''
 try{books=await request('books')}
 catch(err){bookError=err.message}
 finally{bookLoading=false;if(active()==='syndication')render()}
}
function showBooks(){destination='bookhive';state='';query='';render()}
function bookSummary(){
 if(bookError)return muted(bookError)+'<button onclick="loadBooks()">Retry</button>'
 if(!books)return muted('Checking BookHive…')
 const count=s=>books.rows.filter(b=>b.state===s).length
 const info=books.available?count('Not shared')+' dated reads not shared · '+count('Matched')+' matched · '+count('Review')+' to review':'BookHive unavailable. Delivery status is unknown.'
 return '<button class="link" onclick="showBooks()">Books · '+books.rows.length+' journal entries →</button>'+muted(info)+'<a href="/syndication/#books">Manage BookHive ↗</a>'
}
function bookList(){
 const rows=(books?.rows||[]).filter(r=>(!state||state===r.state)&&matching([r.title,r.author,r.year,r.id].join(' ')))
 return panel('BookHive',muted(books?'Checked '+date(books.checked):'Checking…')+rows.map(r=>row('<a href="https://rickymoorhouse.uk/reading/'+r.year+'/#'+encodeURIComponent(r.id)+'">'+esc(r.title)+'</a>',[r.author,r.date,r.reread?'Reread':'',r.rating?'★'.repeat(r.rating):''].filter(Boolean).join(' · '),pill(r.state,r.state==='Review'))).join('')+(rows.length?'':muted('No matching entries.')),pill(rows.length))
}
function flags(){
 return Object.keys(networks).flatMap(k=>data.rows.filter(r=>['Review','Unrecorded'].includes(r[k])).map(r=>({title:r.title,key:k,status:r[k]})))
}
function publisher(){
 if(data.failed)return 'Last check failed'
 if(data.busy)return 'Checking for changes'
 if(!data.checked)return 'No checkpoint'
 if(Date.now()-Date.parse(data.checked)>900000)return 'Check overdue'
 return 'Checked'
}
async function request(url,body){
 const res=await fetch('/quick/'+url,body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
 if(!res.ok)throw Error('Unable to reach Aerie. Try again.')
 const result=await res.json()
 if(result.error)throw Object.assign(Error(result.error),{conflict:result.conflict})
 return result
}
async function refresh(){
 const current=++sequence
 if(active()==='syndication')loadBooks()
 $('#alerts').textContent=''
 const results=await Promise.allSettled([request('cards'),request('overview')])
 if(sequence!==current)return
 if(results[0].status==='fulfilled')cards=results[0].value
 if(results[1].status==='fulfilled')data=results[1].value
 if(results.some(r=>r.status==='rejected'))$('#alerts').innerHTML='Some data could not be refreshed. <button onclick="refresh()">Retry</button>'
 render()
}
function render(){
 const page=['editorial','publishing','syndication'].includes(active())?active():'home'
 document.querySelectorAll('nav a').forEach(a=>a.hash==='#'+page?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'))
 $('#home').style.display=page==='home'?'':'none'
 const v=$('#view')
 v.innerHTML=''
 if(page==='editorial'){
  v.innerHTML=heading('Editorial')+'<div class="filters"><button class="primary" id="new">New idea</button><button id="show-drafts">Source drafts'+(data?' · '+data.drafts.length:'')+'</button><select aria-label="Editorial stage" onchange="filter=this.value;renderList()">'+['Active','Source drafts',...stages,'Scheduled','Published'].map(s=>option(s,filter)).join('')+'</select>'+search()+'</div><div id="list"></div>'
  $('#new').onclick=()=>review({stage:'Idea'})
  $('#show-drafts').onclick=()=>{filter='Source drafts';query='';render()}
  renderList();return
 }
 if(!data){$(page==='home'?'#attention':'#view').innerHTML=muted('Checking Aerie…');return}
 const problems=flags(), jobs=pending()
 if(page==='home'){
  let alerts=''
  if(publisher()!=='Checked'||data.retry)alerts+=row(link(publisher(),'publishing'),date(data.checked))
  if(jobs.length)alerts+=row(link('Quick posts','publishing'),jobs[0].status,pill(jobs.length))
  const reviewCount=cards.filter(c=>editorialStage(c)==='Review').length
  if(reviewCount)alerts+=row(link('Editorial review','editorial'),'Waiting for your review',pill(reviewCount))
  if(problems.length)alerts+=row(link('Check delivery matches','syndication'),[...new Set(problems.map(x=>networks[x.key]))].join(' · '),pill(problems.length,true))
  if(!data.report)alerts+=row(link('No syndication report','syndication'),'Refresh the inventory')
  $('#attention').innerHTML=panel('Needs attention',alerts||muted('No outstanding checks.'),'<button class="link" onclick="refresh()">Refresh</button>')
  $('#next').innerHTML=panel('Up next',cards.filter(c=>editorialStage(c)==='Up next').map(cardRow).join('')||muted('Choose an idea in Editorial.'),link('Editorial →','editorial'))
  $('#recent').innerHTML=panel('Recently published',recent(5),link('More →','publishing'))
 }else if(page==='publishing'){
  const log=data.queue.map(j=>row(esc(j.text.slice(0,100)),date(j.stamp)+' · '+(j.bluesky?'Blog + Bluesky':'Blog only')+' · '+j.status,pill(j.errors>=5?'Review':j.done?'Live':'Queued',j.errors>=5))).join('')
  v.innerHTML=heading('Publishing')+'<div class="grid"><div>'+panel('Publisher',row(esc(publisher()),'Last checkpoint · '+date(data.checked),pill(data.commit||'Unknown',data.failed))+muted('Checks main every five minutes. '+data.retry+' awaiting retry.'))+
  panel('Scheduled',data.scheduled.map(r=>row(esc(r.title),date(r.date))).join('')||muted('No future entries in the publisher checkout.'))+
  panel('Quick posts',log||muted('No submissions yet.'))+(data.skipped?muted(data.skipped+' source files could not be read.'):'')+'</div>'+panel('Recently published',recent(30))+'</div>'
 }else{
  if(!books&&!bookError&&!bookLoading)loadBooks()
  const inventory=destination==='bookhive'?(books?.rows||[]).map(r=>({bookhive:r.state})):data.rows
  v.innerHTML=heading('Syndication')+panel('Reading journal',bookSummary())+panel('Delivery review',muted('Inventory from '+date(data.report)+' · Live pages only. Blog-only posts need no action.')+problems.map(x=>row(esc(x.title),networks[x.key],pill(x.status,true))).join('')+'<p><a href="/syndication/">Refresh inventory or manage deliveries ↗</a></p>')+
  '<div class="filters"><select aria-label="Destination" onchange="destination=this.value;state=\'\';render()">'+Object.entries(networks).map(([k,label])=>option(k,destination,label)).join('')+'</select><select aria-label="Delivery state" onchange="state=this.value;renderList()">'+option('',state,'All states')+[...new Set(inventory.map(r=>r[destination]))].filter(s=>s&&s!=='Not applicable').sort().map(s=>option(s,state,s+' ('+inventory.filter(r=>r[destination]===s).length+')')).join('')+'</select>'+search()+'</div><div id="list"></div>'
  renderList()
 }
}
function renderList(){
 if(active()==='editorial'){
  const drafts=data?.drafts||[]
  const items=cards.filter(c=>(filter==='Active'?!['Done','Scheduled','Published'].includes(editorialStage(c)):editorialStage(c)===filter)&&matching(c.title+' '+c.note+' '+c.category))
  $('#list').innerHTML=filter==='Source drafts'?panel('Source drafts',drafts.filter(d=>matching(d.title+d.source)).map(d=>row('<button class="link" data-src="'+esc(d.source)+'">'+esc(d.title)+'</button>',d.date+' · '+d.source,pill('Draft'))).join('')||muted(data?'No matching drafts.':'Loading drafts…')):
   panel('Editorial list',items.map(cardRow).join('')||muted('No matching items.'),pill(items.length))
 }else{
  if(destination==='bookhive'){$('#list').innerHTML=bookList();return}
  const rows=data.rows.filter(r=>r[destination]&&r[destination]!=='Not applicable'&&(!state||r[destination]===state)&&matching(r.title))
  $('#list').innerHTML=panel(networks[destination],rows.map(r=>row(esc(r.title),'',pill(r[destination]))).join('')||muted('No matching records.'),pill(rows.length))
 }
}
async function save(card){
 await request('cards',card)
 try{cards=await request('cards');render()}
 catch{ $('#alerts').textContent='Saved. Refresh to see your editorial list.' }
}
function review(c){
 const d=data?.drafts.find(r=>r.source===c.source), live=publishedURL(c), scheduled=scheduledCard(c), dialog=$('dialog')
 const source=d?'<details open><summary>Read draft · '+(d.body.trim()?d.body.trim().split(/\s+/).length:0)+' words</summary>'+muted('Publisher checkout')+muted(d.checks.length?'Check '+d.checks.join(', ').toLowerCase():'Summary, image preference and tags present')+'<pre>'+esc(d.body||'No body yet.')+'</pre></details>':scheduled?'<p>Scheduled for '+date(scheduled.date)+'</p>':live?'<p><a target="_blank" rel="noopener" href="'+esc(live)+'">Read published article ↗</a></p>':''
 dialog.innerHTML='<div class="bar"><h2>Editorial review</h2><button id="close">Close</button></div>'+muted(c.source||'Private on Aerie')+source+
 '<label>Working title or idea<textarea rows="2" maxlength="6000" id="title">'+esc(c.title)+'</textarea></label><label>Private stage <select id="stage">'+stages.map(s=>option(s,c.stage)).join('')+'</select></label><label>Notes and next steps<textarea maxlength="10000" id="notes">'+esc(c.note)+'</textarea></label>'+muted('Done hides this card from Active. Reopen it under Done by changing its private stage. Publishing follows the source file.')+'<p role="alert" id="error"></p><footer>'+(c.id&&c.stage!=='Done'?'<button id="done">Mark done</button>':'')+'<button id="copy">Copy to Quick Post</button><button class="primary" id="save">Save changes</button></footer>'
 $('#close').onclick=()=>dialog.close()
 $('#copy').onclick=()=>{
  if((note.value.trim()||kind)&&!confirm('Replace the draft saved on this device?'))return
  const attachment=c.attachment?JSON.parse(c.attachment):null
  const title=$('#title').value
  restoreComposer(attachment?.fallback===title?'':title, attachment)
  dialog.close();location.hash='home';note.focus()
 }
 if($('#done'))$('#done').onclick=()=>{
  $('#stage').value='Done'
  $('#save').click()
 }
 $('#save').onclick=async e=>{
  e.target.disabled=true
  try{await save({...c,title:$('#title').value,note:$('#notes').value,stage:$('#stage').value});dialog.close()}
  catch(err){$('#error').textContent=err.message;e.target.disabled=false}
 }
 dialog.showModal();dialog.scrollTop=0
}
document.addEventListener('click',e=>{
 const {edit,src}=e.target.dataset
 if(edit)review(cards.find(c=>c.id===edit))
 if(src)review(cards.find(c=>c.source===src)||{source:src,title:data.drafts.find(d=>d.source===src).title,stage:'Draft'})
})
addEventListener('hashchange',()=>{query='';filter='Active';render();scrollTo(0,0)})
render();refresh()
