// SQLite-backed Worker harness. No network, live credentials or real model.
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import {randomBytes} from 'node:crypto'
import {catalog} from '../service/catalog.mjs'
import {createService,origin} from '../service/worker.mjs'

export const fixtures = catalog()
export function fakeService(handler) {
  const db = new DatabaseSync(':memory:')
  db.exec(readFileSync('service/drizzle/0000_sessions.sql','utf8'))
  const secret = () => randomBytes(32).toString('hex')
  function prepare(sql,params=[]) {
    const stmt = db.prepare(sql)
    return {bind:(...args) => prepare(sql,args), first:() => stmt.get(...params),run:() => stmt.run(...params)}
  }
  const env = {FILE_PROVIDER_KEY:secret(),FILE_SIGNING_KEY:secret(),FILE_ACCESS_CODE:secret(),
    DB:{prepare,batch:statements => statements.map(s => s.run())}}
  const calls = []
  const impl = createService(fixtures,async (url,options) => {
    const message = JSON.parse(options.body)
    const data = JSON.parse(message.messages[1].content)
    const record = {url,message,data,options}
    calls.push(record)
    return handler(record,env)
  })
  const invoke = (path,data,token,extra={},method='POST') => {
    const headers = {'Origin':origin,'Content-Type':'application/json',...extra}
    if (token) headers['X-ScholarLens-Session'] = token
    return impl.fetch(new Request('https://example.invalid'+path,{method,headers,
      body:data === undefined ? undefined : JSON.stringify(data)}),env)
  }
  async function unlock() {
    const r = await invoke('/session',{code:env.FILE_ACCESS_CODE})
    if (!r.ok) throw Error('Fixture authentication failed')
    return (await r.json()).token
  }
  return {impl, env, db, calls, invoke, unlock}
}

export function answer(value) {
  const text = JSON.stringify(value)
  const event = (body) => 'data: '+JSON.stringify(body)+'\r\n\r\n'
  const response = event({choices:[{delta:{content:text.slice(0,6)}}]}) +
    event({choices:[{delta:{content:text.slice(6)},finish_reason:'stop'}]}) +
    event({choices:[],usage:{total_tokens:120}}) + 'data: [DONE]\n\n'
  return new Response(response,{headers:{'content-type':'text/event-stream'}})
}

export function mockTurn(data, binding = {}) {
  const method = binding.method || 'compare'
  if (!data.planner) return answer({method,goal:'Compare locations',reason:'A grouped summary fits.',
    alternative:'Counts would lose magnitude.'})
  if (!data.analyst) return answer({x:0,y:1,z:null,stat:'median',focus:'highest',period:null,
    ...binding.fields,reason:'Use the measured roles.'})
  if (!data.visualization) {
    const fields = data.measurements.selectable
    return answer({view:data.measurements.views.at(-1),accent:'plum',reason:'The marks support detailed inspection.',
      spotlight:fields.length ? {field:fields[0],order:'high',count:1} : null})
  }
  return answer({approved:true,reason:'The chosen fields and checks support this question.'})
}
