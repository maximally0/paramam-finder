'use strict'
const $=id=>document.getElementById(id)
const icon=n=>'<svg class="i" aria-hidden="true"><use href="#i-'+n+'"></use></svg>'
document.querySelectorAll('u').forEach(u=>u.outerHTML=icon(u.textContent))
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const token=document.querySelector('meta[name=local]').content
const group=(...a)=>a.filter(Boolean).map(esc).join(' · ')
let rows=[],filtered=[],selected=0,view=0,page=0,latest={},revision=-1,busyPoll=false,toastTimer
const views=[
 ['All businesses','building-2',()=>true],
 ['Need review','smartphone',r=>r.status==='Review'],
 ['Accepted','check-check',r=>r.status==='Accepted'],
 ['Missing phone','search-x',r=>['No match','Partial','Rejected'].includes(r.status)],
 ['Unavailable','circle-alert',r=>r.status==='Retry'],
 ['In queue','clock-3',r=>['Searching','Queued'].includes(r.status)]]
const label=s=>s==='Retry'?'Unavailable':s
const pill=s=>'<span class="pill '+s.toLowerCase().replace(' ','-')+'">'+label(s)+'</span>'
const toast=message=>{
 if($('modal').open){let p=$('dialogError')||document.createElement('p');p.id='dialogError';p.textContent=message;$('inside').prepend(p);return}
 $('toast').textContent=message;$('toast').hidden=false
 clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('toast').hidden=true,4800)
}
window.addEventListener('unhandledrejection',e=>toast(e.reason.message||'Action failed. Please try again.'))
async function call(path,data={},timeout=15000){
 const ctrl=new AbortController(),timer=setTimeout(()=>ctrl.abort(),timeout)
 try{
  const response=await fetch('/'+path,{method:'POST',body:data instanceof File?data:JSON.stringify(data),headers:{'X-Key':token},signal:ctrl.signal})
  if(response.headers.get('content-type')==='application/octet-stream')return await response.blob()
  const result=await response.json()
  if(!response.ok)throw Error(result.error||'Could not complete this action.')
  return result
 }catch(e){if(e.name==='AbortError')throw Error('Request timed out. Check the queue before retrying.');throw e}
 finally{clearTimeout(timer)}
}
async function refresh(){
 if(busyPoll)return
 busyPoll=true
 try{
  const s=await call('state',{version:revision},6000)
  $('offline').hidden=true
  latest=s
  if(s.rows){rows=s.rows;revision=s.version;render()}
  if(s.busy)progress()
  document.body.dataset.ready='true'
  if(s.testing && $('records').textContent.includes('Sample Studio')){
   await document.fonts.ready
   if((document.body.classList.contains('plain')||document.fonts.check('14px Tight')) && $('records').offsetHeight>0)await call('rendered')
  }
 }catch(e){$('offline').hidden=false;console.error(e)}
 finally{busyPoll=false}
}
async function action(op,ids=[],more={}){
 await call('action',{op,ids,...more})
 await refresh()
}
function progress(){
 const count=rows.filter(views[5][2]).length
 $('health').textContent=latest.busy?(latest.waiting?'Waiting':'Searching'):count?'Paused':'Ready'
 document.body.classList.toggle('working',latest.busy)
 $('queue').hidden=!count&&!latest.busy
 if(document.activeElement!==$('speed'))$('speed').value=String(latest.rate)
 $('pause').textContent=latest.busy?'Pause':'Resume'
 $('progress').textContent=(rows.length-count)+' of '+rows.length+' processed'+(latest.waiting?' · Next in '+latest.waiting+'s':!latest.busy&&count?' · Paused':'')
 let bar=document.querySelector('progress');bar.max=rows.length||1;bar.value=rows.length-count
 $('notice').textContent=latest.message;$('notice').hidden=!latest.message
 const blocked=rows.find(x=>x.id===latest.issue && x.status==='Retry')
 if(blocked){
  const b=document.createElement('button');b.textContent='Open browser check';b.style.margin='7px 0 0';b.onclick=()=>handoff(blocked);$('notice').append(document.createElement('br'),b)
 }
}
function render(){
 if(!selected&&rows.length)selected=latest.active||rows[0].id
 $('total').textContent=rows.length
 $('mobiles').textContent=rows.filter(r=>r.mobile||r.listed_phone).length
 $('accepted').textContent=rows.filter(views[2][2]).length
 $('directory').textContent=latest.directory?'Overture · Dec 2026':'Not installed'
 $('export').disabled=!rows.length
 $('clear').disabled=!rows.length||latest.busy
 $('retry').disabled=latest.busy||!rows.some(views[4][2])
 $('sweep').disabled=latest.busy||!gaps().length
 $('views').innerHTML=views.map(([name,ic,f],i)=>'<button data-view="'+i+'" class="'+(view===i?'chosen':'')+'">'+icon(ic)+name+'<span>'+rows.filter(f).length+'</span></button>').join('')
 progress()
 showRows()
 detail()
}
function showRows(){
 $('viewtitle').textContent=views[view][0]
 const q=$('filter').value.toLowerCase()
 filtered=rows.filter(r=>views[view][2](r)&&[r.name,r.city,r.gst,r.mobile,r.listed_phone,r.state].join(' ').toLowerCase().includes(q))
 $('filtered').textContent=filtered.length
 page=Math.min(page,Math.max(0,Math.ceil(filtered.length/25)-1))
 const shown=filtered.slice(page*25,page*25+25)
 $('paging').hidden=filtered.length<=25
 $('prev').disabled=!page;$('next').disabled=(page+1)*25>=filtered.length
 $('page').textContent=(page+1)+' / '+Math.ceil(filtered.length/25)
 $('records').innerHTML=shown.map(r=>'<button class="row '+(r.id===selected?'selected':'')+'" data-id="'+r.id+'"><span class="initial a'+(r.id%4)+'">'+esc(r.name.split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase())+'</span><span class="name"><b>'+esc(r.name)+'</b><small>'+group(r.city||r.state,r.mobile||r.listed_phone||r.source||(r.maps?'Google Maps':r.online?'Web enabled':'Local only'))+'</small></span>'+pill(r.status)+icon('chevron-right')+'</button>').join('')
 if(!rows.length)$('records').innerHTML='<button class="drop" id="choose"><span class="folder">'+icon('file-spreadsheet')+'</span><h2>Start with a spreadsheet</h2><p>Drop a CSV or Excel file here, or browse files.</p></button><div class="steps">'+step('list-checks','Preview your list','Choose a sheet and check the first rows before starting.')+step('shield-check','Review possible mobiles','Check the location and source before accepting a number.')+'</div>'
 else if(!shown.length)$('records').innerHTML='<div class="empty"><h2>No businesses in this view</h2><p>Change your filter or choose another list.</p><button id="reset">Show all businesses</button></div>'
}
function step(ic,title,body){return '<div class="step">'+icon(ic)+'<div><b>'+title+'</b><small>'+body+'</small></div></div>'}
function field(ic,title,value){return '<div class="field"><small>'+icon(ic)+title+'</small>'+value+'</div>'}
function detail(){
 let r=rows.find(x=>x.id===selected)
 const el=$('detail')
 if(!r){
  el.innerHTML='<div class="empty"><img src="assets/research-sm.webp" alt=""><h2>Contact inspector</h2><p>Select a business to see its mobile number, address and source checks.</p><button id="how">How matching works '+icon('arrow-up-right')+'</button></div>'
  return
 }
 let url=r.link?.startsWith('https://')?r.link:''
 let idle=latest.busy?' disabled':''
 const phone=r.mobile?'+91 '+r.mobile.slice(0,5)+' '+r.mobile.slice(5):r.listed_phone
 const checked=r.status==='Accepted'
 el.innerHTML='<div class="details">'+pill(r.status)+'<h2>'+esc(r.name)+'</h2><p>'+group(r.city,r.state,r.gst)+'</p><hr>'+
 field('smartphone',r.mobile?'Mobile candidate':'Company phone',phone?'<div class="line"><span class="phone">'+esc(phone)+'</span><button id="copy" aria-label="Copy number" class="icon">'+icon('copy')+'</button></div>':esc(({Queued:'Waiting in queue',Searching:'Looking for a phone…',Retry:'Could not check sources'})[r.status]||'No phone found'))+
 (r.other_phones?field('phone','Other branches',esc(r.other_phones)):'')+
 (r.note?'<p>'+esc(r.note)+'</p>':'')+
 (phone?'<div class="line">'+(checked?'':'<button class="dark" id="accept"'+idle+'>'+icon('check')+' Accept</button>')+'<button id="reject"'+idle+'>Reject</button></div>':'')+
 (r.listing?field('map-pin','Maps listing',esc(r.listing)):'')+

 (r.address?field('map-pin','Address',esc(r.address)):'')+(r.email?field('mail','Email',esc(r.email)):'')+
 (r.source?field('database','Source',url?'<button id="source" class="link">'+esc(r.source)+' '+icon('external-link')+'</button><small>'+esc(url)+'</small>':esc(r.source)+'<small>'+esc(r.link)+'</small>'):'')+
 (r.website?field('globe','Website',esc(r.website)):'')+
 '<hr><div class="line"><button id="recheck"'+idle+'>'+icon('rotate-ccw')+' Check again</button><button id="manual">'+icon('external-link')+' Browser</button></div>'+
 (r.steps?.length?'<hr><h3>Source checks</h3><ol class="activity">'+r.steps.map(x=>'<li>'+esc(x)+'</li>').join('')+'</ol>':'')+'</div>'
 if($('accept'))$('accept').onclick=()=>action('approve',[r.id])
 if($('reject'))$('reject').onclick=()=>confirmAction('Reject this contact?','This removes the suggested number, address and email for this row.','Reject',()=>action('reject',[r.id]))
 if($('copy'))$('copy').onclick=async()=>{try{await navigator.clipboard.writeText(phone)}catch{const a=document.createElement('textarea');document.body.append(a);a.value=phone;a.select();const ok=document.execCommand('copy');a.remove();if(!ok)return toast('Select and copy the number manually.')}toast('Number copied')}
 if($('source'))$('source').onclick=()=>call('open',{link:url})
 $('manual').onclick=()=>handoff(r)
 $('recheck').onclick=()=>{
  modal('Check again','<p>'+esc(r.name)+'</p><label class="edit">'+icon('globe')+'<input id="newsite" aria-label="Website" placeholder="Company website (optional)" value="'+esc(r.website)+'"></label><label><input id="remap" type="checkbox" '+(r.maps?'checked':'')+'> Search Google Maps first (sends name and location)</label><label><input id="network" type="checkbox" '+(!r.maps&&(r.online||r.website)?'checked':'')+'> Allow web fallback</label><p>'+privacy+'</p><p>Rechecking replaces this suggestion and resumes the queue.</p><button class="dark" id="go">Check again</button>')
  $('remap').onchange=()=>{if($('remap').checked)$('network').checked=false}
  $('network').onchange=()=>{if($('network').checked)$('remap').checked=false}
  $('go').onclick=async()=>{await action('recheck',[r.id],{web:$('network').checked,maps:$('remap').checked,website:$('newsite').value});$('modal').close()}
 }
}
function modal(title,html){$('modal').classList.remove('wide');$('title').textContent=title;$('inside').innerHTML=html;if(!$('modal').open)$('modal').showModal()}
function confirmAction(title,message,ok,fn){
 modal(title,'<p>'+esc(message)+'</p><button class="dark" id="ok">'+esc(ok)+'</button>')
 $('ok').onclick=()=>{$('modal').close();return fn()}
}
$('close').onclick=()=>$('modal').close()
const privacy='Web fallback visits supplied or inferred sites and may send names and locations to Yahoo and DuckDuckGo. GSTIN fields stay local.'
$('maps').onchange=()=>{
 if($('maps').checked)$('online').checked=false
 $('privacy').textContent=$('maps').checked?'Maps receives the business name and location. GSTIN stays local.':$('online').checked?privacy:'Lookups stay on this device.'
 $('webmode').textContent=($('online').checked?'On':'Off')+' for new rows'
}
$('online').onchange=()=>{
 if($('online').checked)$('maps').checked=false
 $('privacy').textContent=$('online').checked?privacy:'Lookups stay on this device.'
 $('webmode').textContent=($('online').checked?'On':'Off')+' for new rows'
}
function gaps(){return rows.filter(r=>['No match','Retry','Partial'].includes(r.status)).map(r=>r.id)}
$('sweep').onclick=()=>confirmAction('Search '+gaps().length+' gaps online?',privacy+' This reruns all missing, partial and unavailable entries.','Start web checks',()=>action('web',gaps(),{web:true}))
$('retry').onclick=()=>action('retry')
$('speed').onchange=async()=>{await call('rate',{seconds:Number($('speed').value)});await refresh()}
$('pause').onclick=()=>action(latest.busy?'pause':'run')
$('clear').onclick=()=>confirmAction('Clear workspace?','All saved rows will be removed from this preview. Export a copy first.','Remove rows',()=>{selected=0;view=0;return action('clear')})
$('theme').onclick=()=>{$('theme').innerHTML=icon(document.body.classList.toggle('night')?'sun':'moon')}
function help(){
 modal('Finder by Paramam','<p>Queue preview 0.4 · Single searches use Google Maps first. Names and locations go to Google. Imports require a separate check mark. Maps mode does not use Yahoo or DuckDuckGo. A missed match falls back to the local directory. Closing pauses pending work. Resume when you reopen Finder.</p><h3>Matching</h3><p>Use a trading name and city for the best results. We compare normalized names and locations with the December 2026 Overture Places extract. Coverage varies. Directory numbers may be old or shared. Review every match.</p><h3>Optional web checks</h3><p>'+privacy+' Use Browser to complete checks manually and paste a number. A block or timeout can leave a row unavailable. Add a site with Check again or retry later.</p><h3>Spreadsheets</h3><p>Check the proposed columns and row range. Only the selected business details are retained. Export includes all rows and source notes. Clear workspace removes this preview’s saved rows.</p><button id="credits">Overture Maps attribution '+icon('external-link')+'</button>')
 $('credits').onclick=()=>call('open',{link:'https://docs.overturemaps.org/attribution/#places'})
}
$('help').onclick=help
$('views').onclick=e=>{const b=e.target.closest('[data-view]');if(b){view=Number(b.dataset.view);page=0;$('filter').value='';render();selected=filtered[0]?.id||0;showRows();detail()}}
$('filter').oninput=()=>{page=0;showRows()}
$('prev').onclick=()=>{page--;showRows();$('records').scrollIntoView()}
$('next').onclick=()=>{page++;showRows();$('records').scrollIntoView()}
$('records').onclick=e=>{
 const b=e.target.closest('button')
 if(!b)return
 if(b.id==='choose')return importDialog()
 if(b.id==='reset'){view=0;$('filter').value='';render();return}
 selected=Number(b.dataset.id);showRows();detail();$('detail').scrollTop=0
}
$('detail').addEventListener('click',e=>{if(e.target.closest('#how'))help()})
$('more').onclick=()=>{$('extra').hidden=!$('extra').hidden;$('more').setAttribute('aria-expanded',String(!$('extra').hidden));$('more').textContent=$('extra').hidden?'More':'Less'}
$('new').onclick=()=>{$('search').reset();$('name').focus()}
const keys=['name','city','state','gst','website']
$('name').onpaste=async e=>{
 const text=e.clipboardData.getData('text/plain').trim()
 if(!/[\t,;\n|]/.test(text))return
 e.preventDefault()
 if(text.split(/\r?\n/).length>1){
  importDialog()
  await load(new File([text],'Pasted rows.csv',{type:'text/csv'}))
  return
 }
 const row=await call('paste',{text})
 for(const k of keys)$(k).value=row[k]||''
 if($('extra').hidden&&(row.gst||row.website))$('more').click()
 toast('Check the detected fields before searching.')
}
async function add(list,web,maps=$('maps').checked){
 if(!maps&&!latest.directory&&!web)return confirmAction('Use public web search?',privacy,'Search online',()=>add(list,true))
 const ids=await call('add',{rows:list,online:web,maps},45000)
 if($('modal').open)$('modal').close()
 if(!ids.length)return toast('Already saved. Select the row and use Check again.')
 selected=ids[0];view=0;page=Math.floor(rows.length/25);$('filter').value=''
 await refresh()
 if(ids.length!==list.length)toast((list.length-ids.length)+' duplicate rows skipped.')
 return true
}
$('search').onsubmit=async e=>{
 e.preventDefault()
 const row=Object.fromEntries(keys.map(k=>[k,$(k).value.trim()]))
 if(row.website&&!$('maps').checked&&!$('online').checked)return confirmAction('Use the website?',privacy,'Allow for this row',async()=>{if(await add([row],true))$('search').reset()})
 if(await add([row],$('online').checked))$('search').reset()
}
function importDialog(){
 modal('Import a list','<p>Finder looks for names, GSTINs, locations, websites and mobiles, even when column labels are missing. You can change the suggestions.</p><label class="drop">'+icon('file-spreadsheet')+'Choose Excel or CSV<input hidden type="file" id="file" multiple accept=".xlsx,.csv"></label><div id="preview"></div>')
 $('file').onchange=e=>load([...e.target.files])
}
$('import').onclick=importDialog
window.ondragover=e=>e.preventDefault()
window.ondrop=e=>{e.preventDefault();importDialog();load([...e.dataTransfer.files])}
async function load(input){
 const files=Array.isArray(input)?input:[input]
 if(!files.length)return
 if(files.length>40)throw Error('Select at most 40 files together.')
 const sets=[]
 try{
  for(const file of files){
   if(!/\.(csv|xlsx)$/i.test(file.name))throw Error('Choose .csv or .xlsx files.')
   $('preview').textContent='Reading '+file.name+'…'
   const u=await call(file.name.toLowerCase().endsWith('xlsx')?'xlsx':'csv',file,60000)
   const index=u.configs.findIndex(c=>c.mapping.name!==undefined)
   sets.push({...u,file,index:Math.max(0,index)})
  }
 }catch(e){$('preview').textContent=e.message;return}
 let {file,batch,configs}=sets[0]
 const titles={name:'Business *',city:'City',state:'State',gst:'GSTIN',website:'Website',mobile:'Mobile'}
 modal('Check the columns','<small>'+esc(file.name)+' · Detected locally. Review before running.</small><select id="sheet" aria-label="Sheet">'+configs.map((s,i)=>'<option value="'+i+'">'+esc(s.title)+' · '+s.total+' rows</option>').join('')+'</select><div id="mapFields"></div><div id="sample"></div><label><input type="checkbox" id="usemaps" > Google Maps first · sends names and locations to Google</label><label><input type="checkbox" id="allow" '+($('online').checked?'checked':'')+'> Enable web fallback for this list</label><small>'+privacy+'</small><div class="line btns"><button id="back">Choose another file</button><button class="dark push" id="start" disabled>Import</button></div>')
 $('modal').classList.add('wide')
 $('inside').querySelector('small').textContent=files.length+' file(s) · Review detected columns before running.'
 $('sheet').insertAdjacentHTML('beforebegin','<select id="pickfile" aria-label="File">'+files.map((f,i)=>'<option value="'+i+'">'+esc(f.name)+'</option>').join('')+'</select>')
 $('sample').insertAdjacentHTML('afterend','<label>Online pace <select id="pace"><option value="60">One company per minute</option><option value="30">One every 30 seconds</option></select></label><small id="duration"></small>')
 $('pace').value=String(latest.rate||60)
 $('usemaps').checked=$('maps').checked

 $('back').onclick=importDialog
 $('usemaps').onchange=()=>{if($('usemaps').checked)$('allow').checked=false}
 $('allow').onchange=()=>{if($('allow').checked)$('usemaps').checked=false}
 const payload=()=>({batch,index:Number($('sheet').value),config:{mapping:Object.fromEntries(Object.keys(titles).filter(k=>$('m'+k).value!=='').map(k=>[k,Number($('m'+k).value)])),start:Number($('first').value),end:Number($('last').value)}})
 let serial=0,expected=0
 const current=()=>sets[Number($('pickfile').value)]
 const all=()=>sets.map(s=>({batch:s.batch,index:s.index,config:s.configs[s.index]}))
 function estimate(){
  const secs=Math.max(0,expected-1)*Number($('pace').value)
  $('duration').textContent=($('allow').checked||$('usemaps').checked)?'Estimated pacing time for '+expected+' rows · '+Math.floor(secs/3600)+'h '+Math.ceil(secs%3600/60)+'m. Keep Finder open and the computer awake. Provider limits may pause the queue.':'Local only · no lookup delay.'
 }
 for(const id of ['pace','allow','usemaps'])$(id).addEventListener('change',estimate)

 const check=async()=>{
  let request=++serial
  $('start').disabled=true;$('sample').textContent='Checking rows…'
  try{
   const d=payload()
   current().index=d.index;Object.assign(configs[d.index],d.config)
   if(d.config.mapping.name===undefined)throw Error('Select the column containing company names.')
   const s=await call('mapping',d,60000)
   if(request!==serial)return
   current().count=s.count
   expected=sets.reduce((n,x)=>n+(x.count||0),0)
   estimate()
   $('sample').innerHTML='<h3>'+s.count+' ready · '+s.skipped+' skipped</h3><small>'+esc([s.derived?s.derived+' states inferred from GSTIN':'',s.repaired?s.repaired+' shifted GSTINs recovered':''].filter(Boolean).join(' · '))+'</small><div class="examples">'+s.rows.map(r=>'<div><b>'+esc(r.name)+'</b><small>'+group(r.city,r.state,r.gst,r.website,r.provided)+'</small></div>').join('')+'</div>'
   $('start').disabled=!expected||sets.some(x=>!x.count)
   if($('start').disabled)$('sample').insertAdjacentHTML('beforeend','<small>Review files without usable rows in the file selector.</small>')
   $('start').textContent='Import '+expected+' rows'
  }catch(e){if($('sample')&&request===serial)$('sample').textContent=e.message}
 }
 const layout=()=>{
  let s=configs[Number($('sheet').value)]
  $('mapFields').innerHTML=(s.uncertain.length?'<p class="warn">Check the suggested '+s.uncertain.map(k=>titles[k]).join(', ')+' columns.</p>':'')+'<div class="mapping">'+Object.keys(titles).map(k=>'<label>'+titles[k]+'<select id="m'+k+'"><option value="">Ignore</option>'+s.columns.map((v,j)=>'<option value="'+j+'" '+(s.mapping[k]===j?'selected':'')+'>'+esc(v)+'</option>').join('')+'</select></label>').join('')+'<label>First data row<input type="number" id="first" min="1" max="'+s.total+'" value="'+s.start+'"></label><label>Last data row<input type="number" id="last" min="1" max="'+s.total+'" value="'+s.end+'"></label></div>'
  $('mapFields').onchange=check;check()
 }
 function showFile(){
  const entry=current()
  batch=entry.batch;configs=entry.configs
  $('sheet').innerHTML=configs.map((s,i)=>'<option value="'+i+'">'+esc(s.title)+' · '+s.total+' rows</option>').join('')
  $('sheet').value=entry.index;layout()
 }
 for(const [i,entry] of sets.entries()){
  try{entry.count=(await call('mapping',all()[i],60000)).count}catch{entry.count=0}
  $('pickfile').options[i].textContent=entry.file.name+' · '+(entry.count||'Check columns')
 }
 $('pickfile').onchange=showFile
 $('sheet').onchange=layout;showFile()
 $('start').onclick=async()=>{
  $('start').disabled=true
  try{
   const ids=await call('import',{files:all(),rate:Number($('pace').value),online:$('allow').checked,maps:$('usemaps').checked},90000)
   $('modal').close()
   if(ids.length){selected=ids[0];view=0;page=Math.floor(rows.length/25);$('filter').value='';await refresh()}
   toast(ids.length+' added · '+(expected-ids.length)+' duplicates skipped.')
  }finally{if($('start'))$('start').disabled=false}
 }
}
function handoff(r){
 modal('Finish in your browser','<p>'+group(r.name,r.city,r.state)+'</p><div class="line"><button id="manualMaps">Google Maps '+icon('external-link')+'</button><button id="web">Web search '+icon('external-link')+'</button></div><p>Search opens in your own browser with the business name and location. Complete any verification there. Finder cannot read your browser session.</p><label class="edit">'+icon('phone')+'<input id="number" aria-label="Mobile" placeholder="Indian mobile number"></label><label class="edit">'+icon('link-2')+'<input id="evidence" aria-label="Source" placeholder="Public source URL (optional)"></label><label><input type="checkbox" id="continue" checked> Resume remaining lookups after saving</label><button class="dark" id="saveManual">Save for review</button>')
 let query=encodeURIComponent([r.name,r.city,r.state].join(' '))
 $('manualMaps').onclick=()=>call('open',{link:'https://www.google.com/maps/search/?api=1&query='+query})
 $('web').onclick=()=>call('open',{link:'https://www.google.com/search?q='+query+'%20contact'})
 $('saveManual').onclick=async()=>{
  await call('manual',{id:r.id,phone:$('number').value,link:$('evidence').value,resume:$('continue').checked})
  $('modal').close();await refresh();toast('Saved for review.')
 }
}

$('export').onclick=async()=>{
 const result=await call('export',{},300000)
 if(result instanceof Blob){const a=document.createElement('a');a.href=URL.createObjectURL(result);a.download='Paramam Contacts.xlsx';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)}
 if(result)toast('Excel export ready.')
}
refresh();setInterval(refresh,700)

