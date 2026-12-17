// Review edition. The server owns model access and quota. SQL stays in this browser.
const enc=new TextEncoder()
const stringify=JSON.stringify
const json=x=>new Response(stringify(x),{headers:{'Content-Type':'application/json'}})
const jobs=new Map()
let catalog,template,usage,versions
async function load(){
 if(versions)return
 const [a,b,c]=await Promise.all([fetch('/catalog.json').then(r=>r.json()),fetch('/template.txt').then(r=>r.text()),fetch('/api/usage').then(r=>r.json())])
 if(!c.scope)throw Error('Session expired. Please reload.')
 catalog=a;template=b;usage=c
 versions=Object.fromEntries(a.runs.map(d=>[d.id,{...d,example:true}]))
 for(const name of Object.keys(sessionStorage).filter(x=>x.startsWith(c.scope+':'))){
   const d=JSON.parse(sessionStorage.getItem(name))
   versions[d.id]=d
 }
}
function update(q){
 usage={...usage,...q}
 const badge=document.getElementById('allowance')
 if(badge)badge.innerText=q.jobs+' runs · '+q.calls+' calls left'
}
function rows(tables,n=2){
 return Object.fromEntries(Object.entries(tables).map(([name,arr])=>[name,{count:arr.length,columns:Object.keys(arr[0]||{}),sample:arr.slice(0,n).map(row=>Object.fromEntries(Object.entries(row).map(([k,v])=>[k,typeof v==='string'?v.slice(0,125):v])))}]))
}
const js=x=>stringify(x).replaceAll('<','\\u003c')
function frame(v,token){
 const code=v.code
 if(typeof code!=='string'||code.length>40000||!/\bfunction\s+render\s*\(/.test(code)||/\b(fetch|XMLHttpRequest|WebSocket|EventSource|navigator|document\s*\.\s*(write|cookie)|location|window\s*\.\s*parent|opener|postMessage|eval|Worker|import\s*\(|localStorage|sessionStorage|setInterval)\b|<\/?script|while\s*\(\s*true\s*\)/i.test(code))throw Error('Render using only the local libraries and provided container.')
 const nonce=template.match(/script-src 'nonce-([^']+)'/)[1]
 return template.replaceAll(nonce,crypto.randomUUID()).replace('"SL_TOKEN_HERE"',()=>js(token)).replace('{"placeholder": "SL_DATA_HERE"}',()=>js(v.tables)).replace('function render(){/*SL_CODE_HERE*/}',()=>code)
}
export function downloadFigure(v){
 const node=document.createElement('iframe')
 node.sandbox='allow-scripts'
 node.srcdoc=frame(v,'')
 node.style='border:0;width:100vw;height:100dvh'
 const payload='<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width"><title>ScholarLens</title><body style="margin:0">'+node.outerHTML
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([payload],{type:'text/html'}));a.download='ScholarLens.html';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
async function check(v){
 const token=crypto.randomUUID(),html=frame(v,token)
 return new Promise((resolve,reject)=>{
 const f=document.createElement('iframe')
 f.sandbox='allow-scripts';f.style='position:fixed;left:-1200px;top:0;width:900px;height:560px;visibility:hidden'
 const timer=setTimeout(()=>end(null,'No valid browser render within 6 seconds'),6000)
 const end=(data,error)=>{clearTimeout(timer);window.removeEventListener('message',event);f.remove();error?reject(Error(error)):resolve(data)}
 const event=e=>{
   if(e.source!==f.contentWindow||e.data?.token!==token)return
   if(e.data.kind==='error')end(null,String(e.data.payload).slice(0,240))
   else if(e.data.kind==='ready'){
     const stats=e.data.payload
     if(!stats.marks||!stats.visible||stats.invalid)end(null,'Check binding or geometry: '+stringify(stats))
     else end(stats)
   }
 }
 window.addEventListener('message',event);f.srcdoc=html;document.body.appendChild(f)
 })
}
function query(queries,previous={},selection={},signal){
 return new Promise((resolve,reject)=>{
 const worker=new Worker('/query.js')
 const finish=(data,err)=>{worker.terminate();clearTimeout(timer);err?reject(Error(err)):resolve(data)}
 const timer=setTimeout(()=>finish(null,'SQL time limit reached'),16000)
 worker.onmessage=e=>finish(e.data.out,e.data.error)
 worker.onerror=()=>finish(null,'The analysis database could not open. Reload and try again.')
 signal?.addEventListener('abort',()=>finish(null,'Cancelled'),{once:true})
 worker.postMessage({queries,previous,selection})
 })
}
const fingerprint=async tables=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',enc.encode(stringify(tables)))).slice(0,8),n=>n.toString(16).padStart(2,'0')).join('')
async function run({question,parent,selection={},linked},signal,send){
 const job=crypto.randomUUID(),started=Date.now(),history=[]
 const event=(role,action,detail='')=>{
  const step={role,action,detail,seconds:Math.round((Date.now()-started)/100)/10}
  history.push(step);send({step})
 }
 let tokens=0,calls=0
 async function ask(role,data){
   signal.throwIfAborted()
   const r=await fetch('/api/generate',{method:'POST',signal,headers:{'Content-Type':'application/json','X-Review':'research'},body:stringify({role,job,data})})
   const a=await r.json()
   if(!r.ok||!a.output)throw Error(a.error||'Provider unavailable')
   update(a.quota);calls++;tokens+=a.tokens
   const text=a.output.trim().replace(/^\x60{3}[a-z]*\s*|\s*\x60{3}$/gi,'')
   return role==='visual'?text:JSON.parse(text)
 }
 const prev=versions[parent]||{},input=prev.tables||{}
 const base={question,prior:{title:prev.title,question:prev.question,scope:prev.scope,method:prev.method,goal:prev.goal},
 previous_tables:rows(Object.fromEntries(Object.entries(input).map(([k,v])=>['prev_'+k,v])),1),
 selection:rows(Object.fromEntries(Object.entries(selection).map(([k,ids])=>['picked_'+k,ids.map(i=>input[k][i])])),3)}
 const save=async d=>{
   signal.throwIfAborted()
   const id=crypto.randomUUID().replaceAll('-','').slice(0,16)
   const doc={...d,id,question,parent,selection,history,tokens,calls,created:Date.now()/1000,example:false,model:usage.model,snapshot:catalog.dataset.sha256,fingerprint:d.tables===input?prev.fingerprint:await fingerprint(d.tables)}
   versions[id]=doc
   try{sessionStorage.setItem(usage.scope+':'+id,stringify(doc))}catch{}
   send({result:id})
 }
 if(linked){
   const d=versions[linked]
   if(!Object.keys(selection).some(k=>stringify(d.queries).includes('picked_'+k)))throw Error('Select the original kind of mark')
   event('Analyst','Repeat the linked computation','Saved SQL with the updated selection')
   const tables=await query(d.queries,input,selection,signal)
   const checks=await check({...d,tables})
   return save({...d,linkedFrom:linked,title:'Updated selection',tables,checks,caption:'The linked query was recomputed for the selected rows.'})
 }
 event('Planner','Inspect data catalog','Schema, sample values and previous selections')
 const plan=await ask('planner',base)
 if(plan.mode==='clarify')throw Error(plan.scope)
 event('Planner','Set analysis scope',plan.scope)
 base.plan=plan
 let tables=prev.tables&&plan.mode==='reuse'?input:null,method=tables?prev.method:'',queries={},code='',repair=''
 if(tables)event('Analyst','Reuse verified rows',prev.fingerprint)
 for(let i=0;i<3;i++){
  let stage=tables?'visual':'sql'
  try{
   if(!tables){
    event('Analyst','Compose read-only SQL')
    const a=await ask('analyst',{...base,priorSQL:prev.queries,fix:repair,previousAttempt:queries})
    method=a.method;queries=a.queries
    tables=await query(queries,input,selection,signal)
    event('Analyst','Query complete',method)
   }
   stage='visual'
   event('Visualization','Choose an algorithm and write code','D3, Plot or native SVG')
   const summary=rows(tables,4)
   code=await ask('visual',{request:question,objective:plan,method,tables:Object.fromEntries(Object.entries(summary).map(([k,v])=>[k,v.sample])),counts:Object.fromEntries(Object.entries(summary).map(([k,v])=>[k,v.count])),priorDesign:prev.algorithm,repair,lastCode:code?code.slice(0,12000):tables===input?prev.code?.slice(0,11000):undefined})
   const algorithm=code.split('\n')[0].replace(/^\/\/\s*/,'').slice(0,250)
   event('Visualization','Test the figure in this browser',algorithm)
   const checks=await check({code,tables})
   event('Reviewer','Inspect the query and figure',checks.visible+' visible marks')
   const review=await ask('review',{request:question,scope:plan,queries,method,tables:rows(tables,2),selected:base.selection,code:code.slice(0,12500),checks})
   if(review.decision!=='pass'){stage=review.decision;throw Error(review.note)}
   event('Reviewer','Ready for inspection',review.note)
   return save({...plan,tables,queries,method,checks,algorithm,code,caption:review.caption})
  }catch(e){
    if(signal.aborted||/provider|reload|allowance|expired|too large|request could not/i.test(e.message)||i===2)throw e
    repair=e.message.slice(0,350)
    event('Reviewer','Repair requested',repair)
    if(stage==='sql'){tables=null;code=''}
  }
 }
}
export async function appFetch(path,opts){
 await load()
 const url=new URL(path,location.href)
 if(path==='/api/start'){
  const runs=Object.values(versions).map(({title,id,parent,created,example,archived,fingerprint})=>({title,id,parent,created,example,archived,fingerprint})).sort((a,b)=>b.created-a.created)
  return json({dataset:catalog.dataset,runs,config:{live:true,model:usage.model},token:'review',quota:usage})
 }
 if(path.startsWith('/api/version/'))return json(versions[url.pathname.split('/').pop()])
 if(path.startsWith('/api/frame/'))return new Response(frame(versions[url.pathname.split('/').pop()],url.searchParams.get('token')))
 if(path.startsWith('/api/papers')){
   const ids=url.searchParams.get('ids').split(',').filter(id=>/^W[0-9]+$/.test(id)).slice(0,500)
   if(!ids.length)return json([])
   const d=await query({works:"select * from papers where paper_id in ('"+ids.join("','")+"') order by year desc"})
   return json(d.works)
 }
 const data=JSON.parse(opts.body)
 if(path==='/api/stop'){jobs.get(data.key)?.abort();return json({})}
 const controller=new AbortController()
 jobs.set(data.key,controller)
 return new Response(new ReadableStream({start(s){
  const send=v=>s.enqueue(enc.encode('data: '+stringify(v)+'\n\n'))
  run(data,controller.signal,send).catch(e=>send({error:e.message})).finally(()=>{jobs.delete(data.key);s.close()})
 }}))
}
