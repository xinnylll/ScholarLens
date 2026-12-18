import assert from 'node:assert/strict'
import {answer, fakeService, fixtures, mockTurn} from './sol_worker_mock.mjs'
import {origin} from '../service/worker.mjs'
import {readBounded} from '../service/provider.mjs'

const profile = {scope:'all', size:4, fields:['area','mass'].map((name,index)=>({index,name,
  kind:index ? 'number' : 'category',valid:4,missing:0,invalid:0,distinct:index?4:2,unit:''})),
  available:['compare','counts'], previous:null}
const start = () => ({job:crypto.randomUUID(),step:0,context:{question:'Median mass by area',profile}, report:null})
const measurements = {used:4,excluded:0,tables:{observations:2},selectable:['value'],
  views:Object.keys(fixtures.designs).filter(k => fixtures.designs[k].accepts === 'ranked')}
const checks = [[900,560],[390,844],[1440,900]].map(([width,height])=>({width,height,
  marks:2,covered:2,tooltip:true,keyboard:true,click:true}))
const mock = fakeService(({data}) => mockTurn(data))
const {invoke,calls,env,db} = mock
const status = async (op,n) => {const r=await op; assert.equal(r.status,n); return r}
const preflight = await status(invoke('/step',undefined,null,{'Access-Control-Request-Method':'POST'},'OPTIONS'),204)
assert.equal(preflight.headers.get('Access-Control-Allow-Origin'),origin)
assert(!preflight.headers.has('Access-Control-Allow-Credentials'))
assert.equal((await status(invoke('/',undefined,null,{},'GET'),302)).headers.get('Location'),origin+'/ScholarLens/#live')
assert(!(await status(invoke('/session',{},null,{Origin:'https://other.invalid'}),403)).headers.has('Access-Control-Allow-Origin'))
await status(invoke('/step',start()),401)
await status(invoke('/session',{code:'guest',data:42}),400)
await status(invoke('/session',{code:'x'.repeat(600)}),413)
await status(invoke('/session',{code:'x'},null,{'Content-Type':'text/plain'}),415)
for (let i=0;i<12;i++) await status(invoke('/session',{code:'incorrect'},null,{'CF-Connecting-IP':'192.0.2.1'}),401)
await status(invoke('/session',{code:env.FILE_ACCESS_CODE},null,{'CF-Connecting-IP':'192.0.2.1'}),429)
const a = await mock.unlock(), b = await mock.unlock()
const send = (v,t=a) => invoke('/step',v,t)
for (const change of [
  v=>v.url='https://unrelated.invalid', v=>v.model='different', v=>v.context.profile.filename='private',
  v=>v.context.profile.fields[0].min='private',v=>v.context.profile.fields[0].distinct=12,
  v=>v.context.question=' ', v=>v.context.profile.available=['__proto__'], v=>v.report={rows:[1]},
  v=>v.step=4,v=>v.job='bad',v=>v.context.profile.previous={method:'compare',name:'no'},
]) {
  const item=structuredClone(start()); change(item); await status(send(item),400)
}
assert.equal(calls.length,0)
const req = start()
const responses = await Promise.all([send(req),send(req),send(req)])
assert.deepEqual(responses.map(r=>r.status).sort(),[200,409,409])
const first = await responses.find(r=>r.ok).json()
assert.equal(calls.length,1)
assert.equal(first.receipt.model,'gpt-6.2-sol')
assert.equal(first.receipt.tokens,120)
assert.match(calls[0].url,/^https:\/\/www\.168hours\.top:20004\/v1\/chat\/completions$/)
assert.equal(calls[0].options.redirect,'manual')
assert.equal(calls[0].message.stream,true)
assert.equal(calls[0].message.model,first.receipt.model)
assert.equal(calls[0].message.messages.length,2)
assert.deepEqual(Object.keys(calls[0].data.methods),profile.available)
assert(Object.values(fixtures.methods).every(method=>method.capabilities && !method.keywords))
assert.match(fixtures.methods.connections.capabilities,/Louvain.*betweenness/)
for (const method of Object.values(fixtures.methods)) {
  assert.equal(method.outputs.length, method.presentations.length)
  assert(method.presentations.every(choices=>choices.length>0))
}
assert(calls[0].data.methods.compare.presentations.flat().some(name=>/horizontal bars/i.test(name)))
for(const s of [a,b,...Object.values(env).filter(x=>typeof x==='string')]){
  assert(!JSON.stringify(first).includes(s))
  assert(!JSON.stringify(calls[0].message).includes(s))
}
const second = {...req,context:first.context,step:1}
await status(send(second,b),409)
await status(send({...second,context:{...first.context,question:'Other'}}),409)
await status(send({...second,job:crypto.randomUUID()}),409)
const analyst = await (await status(send(second),200)).json()
await status(send(second),409)
assert.equal(calls.length,2)
const third = {...req,context:analyst.context,step:2,report:measurements}
const incompatible = Object.keys(fixtures.designs).find(k=>fixtures.designs[k].accepts === 'bins')
for (const invalid of [{views:[incompatible]},{used:5},{views:['constructor']},{tables:{rows:2}},{selectable:['secret']},{cells:[1]}]) {
  await status(send({...third,report:{...measurements,...invalid}}),400)
}
const visual = await (await status(send(third),200)).json()
const fourth = {...req,context:visual.context,step:3,report:checks}
await status(send({...fourth,report:checks.slice(1)}),400)
await status(send({...fourth,report:checks.map(v=>({...v,keyboard:false}))}),400)
assert.equal((await (await status(send(fourth),200)).json()).context.reviewer.approved,true)
await status(send(fourth),409)
assert.equal(calls.length,4)
for(const name of ['file_turns','login_windows','file_sessions']) {
  const raw = JSON.stringify(db.prepare('SELECT * FROM '+name).all())
  for(const secret of [a,b,'mass','192.0.2.1','Median',env.FILE_ACCESS_CODE,env.FILE_PROVIDER_KEY])assert(!raw.includes(secret))
}
await status(invoke('/logout',{},a),200)
await status(send(start()),401)
db.prepare('UPDATE file_sessions SET expires=0').run()
await status(send(start(),b),401)
db.close()

// New authorizations have no cumulative job/request cap. Only overlapping calls are limited.
let release
const holding = new Promise(resolve=>{release=resolve})
const slow = fakeService(async ({data})=>{await holding;return mockTurn(data)})
const tokens = await Promise.all(Array.from({length:5},()=>slow.unlock()))
const flights = tokens.slice(0,4).map(t=>slow.invoke('/step',start(),t))
for (let i=0;i<80 && slow.calls.length<4;++i) await new Promise(resolve=>setTimeout(resolve,5))
assert.equal(slow.calls.length,4)
for (const t of tokens) await status(slow.invoke('/step',start(),t),409)
release()
for(const flight of flights) await status(flight,200)
for(let i=0;i<52;i++) await status(slow.invoke('/step',start(),tokens[0]),200)
slow.db.close()
for(const fail of [
  ()=>new Response('upstream detail',{status:500}),()=>Response.redirect('https://other.invalid'),()=>new Response('malformed'),
  ()=>answer({method:'not_authorized'}),()=>new Response('x'.repeat(524289)),
  (_,e)=>answer({decline:e.FILE_PROVIDER_KEY}), ()=>{throw Error('upstream detail')},
]) {
  const {db,env,invoke,unlock,calls}=fakeService(fail), token=await unlock()
  const req=start(),r=await status(invoke('/step',req,token),502)
  const message=await r.text()
  assert(!message.includes('upstream detail') && !message.includes(env.FILE_PROVIDER_KEY))
  await status(invoke('/step',req,token),409)
  assert.equal(calls.length,1)
  db.close()
}
await assert.rejects(readBounded(new Response('excess').body,2,413,'large'),/large/)
const refusal=fakeService(()=>answer({decline:'A causal model is unsupported.'}))
const refused=await refusal.invoke('/step',start(),await refusal.unlock())
assert.match((await refused.json()).decline,/unsupported/)
refusal.db.close()
console.log('PASS · Origin, session expiry, replay and concurrency, 4 signed stages, 52 additional starts, redaction, refusal, provider faults')
