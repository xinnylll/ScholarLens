// This origin is fulfilled entirely from memory and local files. No hosted requests.
import { chromium } from 'playwright'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import assert from 'node:assert/strict'

execFileSync('python',['-X','utf8','-m','tests.worker.fixture'],{stdio:'inherit'})
const {local,responses} = JSON.parse(readFileSync('.local/parity/case.json','utf8'))
const assets = {
  '/':['text/html','<!doctype html><body></body>'],
  '/adapter.js':['text/javascript',readFileSync('tests/worker/adapter.js')],
  '/query.js':['text/javascript',readFileSync('tests/worker/query.js')],
  '/sql-wasm.js':['text/javascript',readFileSync('node_modules/sql.js/dist/sql-wasm.js')],
  '/sql-wasm.wasm':['application/wasm',readFileSync('node_modules/sql.js/dist/sql-wasm.wasm')],
  '/workspace.db':['application/octet-stream',readFileSync('.local/parity/workspace.db')],
  '/template.txt':['text/plain',readFileSync('.local/parity/template.txt')],
  '/catalog.json':['application/json',JSON.stringify({dataset:{sha256:'mock'},runs:[]})],
  '/api/usage':['application/json',JSON.stringify({scope:'mock',jobs:10,calls:50,model:'mock'})],
}
const browser=await chromium.launch({channel:process.env.SL_BROWSER||'chrome',chromiumSandbox:true,
  args:['--disable-background-networking']})
try {
  // Playwright's global service-worker init script probes navigator.serviceWorker
  // in opaque sandbox frames and raises SecurityError. Use an empty offline context
  // with an explicit request allowlist and assert that no service worker starts.
  const page=await browser.newPage({offline:true})
  const asked=[], unexpected=[], pageErrors=[], repairs=[]
  page.on('pageerror', error => pageErrors.push(error.name))
  page.context().on('serviceworker', () => unexpected.push('service worker'))
  const origin='http://127.0.0.1'
  await page.context().route('**/*',async route=>{
    const request=route.request(), url=new URL(request.url())
    const path=url.origin===origin?url.pathname:''
    if (request.headers()['service-worker'] === 'script') {
      unexpected.push('service worker registration')
      return route.abort()
    }
    if (Object.hasOwn(assets,path)) {
      const [contentType,body]=assets[path]
      return route.fulfill({contentType,body})
    }
    if (path==='/api/generate') {
      const {role,data}=request.postDataJSON()
      if (data.repair) {
        const type=/geometry/.test(data.repair)?'binding or geometry':
          /seconds/.test(data.repair)?'render timeout':'script or fixture error'
        repairs.push([role,type])
      }
      asked.push([role,data.question??data.request])
      const answer=responses[role]
      return route.fulfill({json:{output:typeof answer==='string'?answer:JSON.stringify(answer),
        quota:{jobs:9,calls:50-asked.length},tokens:32}})
    }
    unexpected.push(path)
    return route.abort()
  })
  await page.goto(origin)
  const {worker,frames}=await page.evaluate(async question=>{
    // Measure the attached preview before its synchronous script runs. A cold
    // headless browser may otherwise defer layout of this hidden iframe.
    const frames=[]
    const observer=new MutationObserver(records=>{
      for(const change of records)for(const frame of change.addedNodes) {
        if(frame.nodeName!=='IFRAME') continue
        const rect=frame.getBoundingClientRect()
        frames.push([frame.clientWidth,frame.clientHeight,rect.width>0,rect.height>0])
      }
    })
    observer.observe(document.body,{childList:true})
    const {appFetch}=await import('/adapter.js')
    const stream=await appFetch('/api/analyze',{body:JSON.stringify({key:'mock',question})})
    const end=(await stream.text()).trim().split('\n\n').map(line=>JSON.parse(line.slice(6))).at(-1)
    if(!end.result) throw Error(end.error)
    const {queries,tables,calls,checks}=await (await appFetch('/api/version/'+end.result)).json()
    observer.disconnect()
    return {worker:{question,queries,tables,calls,checks},frames}
  },local.question)
  assert.deepEqual(frames,[[900,560,true,true]])
  assert.deepEqual(local.tables.counts,[{year:2020,n:2},{year:2021,n:3},{year:2022,n:1}])
  assert.deepEqual(pageErrors,[])
  assert.deepEqual(repairs,[])
  assert.deepEqual(asked,Object.keys(responses).map(k=>[k,local.question]))
  assert.deepEqual(worker,local)
  assert.deepEqual(unexpected,[])
  console.log('Mock parity passed: Python and review client SQL worker, 3 identical rows and 3 visible marks')
} finally { await browser.close() }
