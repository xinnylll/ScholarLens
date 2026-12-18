import type { FileJob, FileField, FileConfig } from '../src/types'
import type { Engine, Draft, Published } from './client'
import { verify } from './figure'

// This value is compiled into both the client and connect-src by the Pages build.
declare const __FILE_SERVICE__: string
declare const __REVIEWERS__: boolean
// The flag controls availability copy and prevents pointless network requests.
// Tests on loopback supply a fake transport. Server authentication always applies.
export const previewOnly = !__REVIEWERS__ && !['127.0.0.1','localhost','[::1]'].includes(location.hostname)
export const liveModel = 'gpt-6.2-sol'
export const steps = ['Planner', 'Analyst', 'Local calculation', 'Visualization', 'Browser checks', 'Reviewer']
export type Access = {token:string; expires:number; model:string}
export type Profile = {
  scope: FileJob['scope']; size: number; previous: FileConfig | null
  fields: Omit<FileField, 'inferred'|'note'|'max'|'min'>[]; available: string[]
}
export type Pending = {job:FileJob & {aliases?:boolean}; profile:Profile; name:string}
export type Receipt = {
  role:'planner'|'analyst'|'visualization'|'reviewer'; model:string; prompt:string
  elapsed_ms:number; tokens:number|null
}
export type Decision = {
  question:string; profile: Profile
  planner:{goal:string; reason:string; alternative:string; method:string}
  analyst:{reason:string} & Omit<FileConfig,'method'>
  visualization:{view:string; reason:string}
  reviewer:{approved:boolean; reason:string}
}
export type Spotlight = {label:string; table:string; indices:number[]; count:number; order:'high'|'low'}
type Reply = {context?:Decision; receipt:Receipt; decline?:string}

const errors:Record<string,string> = {
  wrong_code:'That access code did not match. Check it and try again.',
  expired:'Your access expired. Enter the code to start again.',
  slow_down:'Too many sign-in attempts. Please wait ten minutes.',
  too_large:'The approved schema is too large. Use a smaller table.',
  invalid:'The service rejected the analysis request. Check the fields and try a simpler question.',
  busy_or_replayed:'Another step is running or this request is no longer valid. Wait for it to finish before starting again.',
  provider_busy:'The model provider is busy. Wait a moment before trying again.',
  timeout:'The model timed out. No additional steps will run.',
  unusable:'The model returned an unsupported decision. Check the column types or rephrase your question.',
  provider:'The model provider did not accept the request. Please try later.',
}
const unavailable = 'The protected service is unavailable. Keep this tab open to retry or use on-device analysis.'
export class ServiceError extends Error {
  constructor(readonly code: string) {super(Object.hasOwn(errors,code) ? errors[code] : unavailable)}
}

async function post<T>(path:'/session'|'/step'|'/logout',body:object,signal:AbortSignal,access?:Access):Promise<T> {
  if (previewOnly) throw new ServiceError('unavailable')
  const headers:Record<string,string> = {'Content-Type':'application/json'}
  if (access) headers['X-ScholarLens-Session'] = access.token
  const limit = new AbortController()
  const timer = setTimeout(() => limit.abort(),path === '/step' ? 105000 : 25000)
  const stop = () => limit.abort()
  try {
    signal.throwIfAborted()
    signal.addEventListener('abort',stop,{once:true})
    const response = await fetch(__FILE_SERVICE__ + path, {method:'POST', mode:'cors', credentials:'omit',
      referrerPolicy:'no-referrer', cache:'no-store', redirect:'error', headers, signal:limit.signal,
      body:JSON.stringify(body)})
    const data = await response.json()
    if (!response.ok) throw new ServiceError(data.error)
    return data
  } catch(e) {
    signal.throwIfAborted()
    if (e instanceof ServiceError) throw e
    throw new ServiceError(limit.signal.aborted ? 'timeout' : 'unavailable')
  } finally {
    clearTimeout(timer)
    signal.removeEventListener('abort',stop)
  }
}
export async function unlock(code:string,signal:AbortSignal) {
  const result = await post<Access>('/session',{code:code.trim()},signal)
  if (!/^[a-f0-9]{64}$/.test(result.token) || !Number.isSafeInteger(result.expires) ||
      result.model !== liveModel) throw new ServiceError('invalid')
  return result
}
export async function signOut(access:Access) {
  await post('/logout',{},new AbortController().signal,access)
}

export async function runAgents(engine:Engine, approved:Pending, access:Access, change:(index:number)=>void,
                                signal:AbortSignal):Promise<Published> {
  const {job,profile} = approved
  const id = crypto.randomUUID()
  const receipts:Receipt[] = []
  let context:Partial<Decision> = {question:job.question,profile}
  async function step(index:number, report:object|null = null) {
    signal.throwIfAborted()
    change(index)
    const result = await post<Reply>('/step',{job:id,step:receipts.length,context,report},signal,access)
    signal.throwIfAborted()
    const r = result.receipt
    if (!r || r.role !== steps[index].toLowerCase() || r.model !== liveModel) throw new ServiceError('invalid')
    receipts.push(r)
    if (result.decline) throw Error('This request could not be completed. ' + result.decline)
    if (!result.context?.[r.role]) throw new ServiceError('unusable')
    context = result.context
  }
  try {
    await step(0)
    await step(1)
    change(2)
    const summary = await engine.send<object>('measure',{job,context})
    await step(3,summary)
    const draft = await engine.send<Draft>('design',{context})
    signal.throwIfAborted()
    change(4)
    const checked = await verify(draft)
    const report = checked.views.map(v => ({
      width:v.width, height:v.height, marks:v.marks, tooltip:v.tooltip, keyboard:v.keyboard_select, click:v.select,
      covered:v.bindings?.reduce((n,b)=>n+b.covered,0)
    }))
    await step(5,report)
    if (!context.reviewer?.approved) throw Error('Review requested a change. ' + (context.reviewer?.reason || 'Check your question.'))
    signal.throwIfAborted()
    change(6)
    return await engine.send<Published>('publish',{...checked,context,receipts})
  } catch(e) {
    await engine.send('cancel').catch(()=>{})
    throw e
  }
}
