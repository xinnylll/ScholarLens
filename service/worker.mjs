import {authorize, complete, Failure, login, logout, requireThat, reserve} from './guard.mjs'
import {approveOutput, keys, prepare, roles, validateStep} from './policy.mjs'
import {ask, model, readBounded} from './provider.mjs'

export const origin = 'https://xinnylll.github.io'
const landing = origin + '/ScholarLens/#live'
const headers = {
  'Cache-Control':'no-store, private', 'X-Content-Type-Options':'nosniff', 'Vary':'Origin',
  'Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
  'Referrer-Policy':'no-referrer', 'X-Robots-Tag':'noindex, nofollow',
}
const cors = {
  'Access-Control-Allow-Origin': origin, 'Access-Control-Allow-Methods':'POST',
  'Access-Control-Allow-Headers':'Content-Type, X-ScholarLens-Session',
  'Access-Control-Max-Age':'300',
}
function json(value, status=200, allow=true) {
  return new Response(JSON.stringify(value), {status,headers:{...headers,...(allow?cors:{}),
    'Content-Type':'application/json; charset=utf-8'}})
}
async function body(request, limit) {
  requireThat(request.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase() === 'application/json',415)
  const len = Number(request.headers.get('Content-Length'))
  requireThat(Number.isSafeInteger(len) && len >= 0 && len <= limit,413,'too_large')
  try { return JSON.parse(await readBounded(request.body,limit,413,'too_large')) }
  catch(e) { if (e instanceof Failure) throw e; throw new Failure(400,'invalid') }
}
async function run(data, env, session, catalog, send) {
  validateStep(data,catalog)
  await reserve(env,session,data,Date.now())
  const role = roles[data.step]
  let result, next
  try {
    const {payload,context} = prepare(data,catalog)
    result = await ask(send,env,catalog.prompts[role],role,payload)
    if (approveOutput(result.answer,role,context,catalog)) next = {...context,[role]:result.answer}
  } finally {
    await complete(env,session.owner,data,next)
  }
  return json(next ? {context:next,receipt:result.receipt} : {decline:result.answer.decline,receipt:result.receipt})
}
export function createService(catalog, send=(url,options) => fetch(url,options)) {
  return {async fetch(request, env) {
    const url = new URL(request.url), path = url.pathname
    if (request.method === 'GET' && path === '/') {
      return new Response(null,{status:302,headers:{...headers,Location:landing}})
    }
    if (request.headers.get('Origin') !== origin) return json({error:'origin'},403,false)
    try {
      requireThat(!url.search && ['/session','/step','/logout'].includes(path),404)
      if (request.method === 'OPTIONS') {
        requireThat(request.headers.get('Access-Control-Request-Method') === 'POST',405)
        return new Response(null,{status:204,headers:{...headers,...cors}})
      }
      requireThat(request.method === 'POST',405)
      requireThat(env.DB && env.FILE_ACCESS_CODE?.length >= 20 && env.FILE_SIGNING_KEY?.length >= 32 &&
        env.FILE_PROVIDER_KEY?.length >= 16,503,'unavailable')
      if (path === '/session') {
        const data = await body(request,512)
        requireThat(keys(data,['code']) && typeof data.code === 'string' && data.code.length <= 128)
        return json({...await login(request,env,data.code.trim(),Date.now()),model})
      }
      const session = await authorize(request,env,Date.now())
      if (path === '/logout') {
        await logout(env,session.owner)
        return json({signedOut:true})
      }
      return await run(await body(request,65536),env,session,catalog,send)
    } catch (e) {
      if (e instanceof Failure) return json({error:e.message},e.status)
      // Never include the upstream body, a stack trace or a request header.
      return json({error:'unavailable'},503)
    }
  }}
}
