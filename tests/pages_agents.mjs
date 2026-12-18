// Real Pages build, local file inputs and SQLite-backed production handler with a fake provider.
import assert from 'node:assert/strict'
import {mkdirSync} from 'node:fs'
import {join} from 'node:path'
import {session, artifacts, files, prefix} from './pages_host.mjs'
import {button, capture, marks, offline, save, settled, synthetic} from './pages_actions.mjs'
import {answer, fakeService, mockTurn} from './sol_worker_mock.mjs'
import {origin} from '../service/worker.mjs'

const dir = join(artifacts, 'agent-files')
mkdirSync(dir,{recursive:true})
const input = synthetic('never-send-me.csv','region,sales,private_note\nsecretWest,9,private1\nsecretWest,3,private2\nsecretEast,1,private3\nsecretEast,,private4')
const question = 'Compare median sales by region'
const service = 'https://scholarlens-sol.zaozaowangjujube.chatgpt.site'
let mode = 'normal', release
const mock = fakeService(async ({data})=>{
  if (mode === 'stop') await new Promise(resolve=>{release=resolve})
  if (mode === 'decline') return answer({decline:'This question is outside the supported analysis.'})
  if (mode === 'offline') return new Response('internal detail',{status:500})
  if (mode === 'bad-review' && data.checks) return answer({approved:false,reason:'Choose a different measurement.'})
  if (mode === 'graph') return mockTurn(data, {method:'connections',fields:{z:2,stat:null,focus:null}})
  return mockTurn(data)
})
const bytes = [], paths = [], leaks = [], errors = []
await session(false,async(p,ctx,url)=>{
  p.on('pageerror',e=>errors.push(e.name))
  await ctx.route('**/*', async route=>{
    const req = route.request(), u = new URL(req.url())
    if (u.origin === new URL(url).origin && u.pathname.startsWith(prefix) && req.method()==='GET' &&
        files.has(u.pathname.slice(prefix.length)||'index.html')) return route.continue()
    if (u.origin !== service || !['/step','/session','/logout'].includes(u.pathname) || u.search) {
      leaks.push([u.origin,req.method()])
      return route.abort()
    }
    const headers = {...req.headers(),origin:origin}
    const raw = req.postData()
    const init = {method:req.method(),headers,body:raw}
    if (req.method()==='POST') {
      paths.push(u.pathname)
      if (u.pathname==='/step') bytes.push(raw)
    }
    const r = await mock.impl.fetch(new Request(u,init),mock.env)
    const h = Object.fromEntries(r.headers)
    h['access-control-allow-origin']=new URL(url).origin
    await route.fulfill({status:r.status,headers:h,body:await r.text()}).catch(()=>{})
  })
  const consent=p.getByRole('checkbox',{name:/permission/})
  const dialog=p.locator('.agentDialog')
  const submit=button(p,'Run AI analysis')
  const open = async()=>{
    await p.locator('#starter').fill(question)
    await p.locator('input[type=file]').setInputFiles(input)
    await dialog.waitFor({timeout:90000})
    await consent.waitFor()
  }
  const approve = async() => {
    await consent.check()
    await submit.click()
  }
  const waitResult = async() => {
    await p.locator('.agentError,.agentBadge').first().waitFor({timeout:40000})
    if(await p.locator('.agentError').count()) throw Error('Analysis interrupted before a result was created.')
    await settled(p)
  }
  try {
    await p.goto(url+'#live')
    await p.getByText('Browser analysis ready',{exact:true}).waitFor({timeout:120000})
    await capture(p,dir,'entry')
    assert.equal(await p.getByRole('link',{name:'AI agents'}).getAttribute('aria-current'),'page')
    await open()
    await capture(p,dir,'consent')
    assert.equal(await submit.isDisabled(),true)
    assert.equal(await p.locator('.shareTable tbody tr').count(),3)
    const displayed = await dialog.locator('pre').textContent()
    assert(!/secretEast|private[1-4]|never-send-me/.test(displayed))
    await consent.check()
    const aliases=p.getByRole('checkbox',{name:/Replace field names/})
    await aliases.check()
    assert(!await consent.isChecked())
    const hidden=JSON.parse(await dialog.locator('pre').textContent()).profile
    assert.deepEqual(hidden.fields.map(f=>f.name),['F1','F2','F3'])
    assert(!JSON.stringify(hidden).includes('private_note'))
    await consent.check()
    await dialog.locator('textarea').fill('Different question')
    assert(!await consent.isChecked())
    await p.keyboard.press('Escape')
    assert.deepEqual(paths,[])
    await open()
    await dialog.locator('input[type=password]').fill('invalid')
    await approve()
    await p.getByRole('alert').getByText(/code did not match/).waitFor()
    assert.equal(mock.calls.length,0)
    assert.deepEqual(paths,['/session'])
    await dialog.locator('input[type=password]').fill(mock.env.FILE_ACCESS_CODE)
    await approve()
    await waitResult()
    assert.equal(mock.calls.length,4)
    assert.deepEqual(JSON.parse(bytes[0]).context, JSON.parse(displayed))
    assert.equal(await p.locator('iframe.figure').getAttribute('sandbox'),'allow-scripts')
    assert.equal(await marks(p).count(),2)
    await capture(p,dir,'result')
    const first=await save(p,dir,'result')
    assert.equal(first.tables.observations[0].value,6)
    assert.deepEqual(first.file.members.observations,[[0,1],[2]])
    assert.equal(first.calls,4)
    assert.equal(first.tokens,480)
    assert.equal(first.checks.views.length,3)
    assert.equal(first.receipts.length,4)
    assert.equal(first.design.marks[0].tag,'circle')
    for(const secret of [mock.env.FILE_ACCESS_CODE,mock.env.FILE_PROVIDER_KEY,mock.env.FILE_SIGNING_KEY]) {
      assert(!JSON.stringify(first).includes(secret))
    }
    await offline(ctx,await save(p,dir,'standalone','html'),first)
    await p.getByText('Agent activity',{exact:true}).click()
    await capture(p,dir,'activity')
    await p.locator('.quickPick').click()
    await button(p,'Inspect 2 rows').click()
    await p.getByRole('dialog').getByText('private1',{exact:true}).first().waitFor()
    await p.keyboard.press('Escape')
    await p.locator('#follow').fill('Find the median within this selection')
    await button(p,'Review AI question').click()
    await dialog.waitFor()
    assert.equal(JSON.parse(await dialog.locator('pre').textContent()).profile.size,2)
    assert.equal(await dialog.locator('input[type=password]').count(),0)
    assert.equal(mock.calls.length,4)
    const old=await p.locator('iframe.figure').elementHandle()
    await approve()
    await settled(p,old)
    const second=await save(p,dir,'follow')
    assert.equal(first.id,second.parent)
    assert.deepEqual(second.file.indices,[0,1])
    assert.deepEqual(second.file.members.observations,[[0,1]])
    assert.equal(mock.calls.length,8)
    for(const v of [...bytes,...mock.calls.map(call=>JSON.stringify(call.message))]) {
      assert(!/private[1234]|secretWest|secretEast|never-send-me|fileId|tables":\{"observations":\[/.test(v))
      assert(!v.includes(mock.env.FILE_ACCESS_CODE))
    }
    await button(p,'New file').click()
    await p.setViewportSize({width:375,height:810})
    await open()
    await capture(p,dir,'mobile-consent')
    mode='stop'
    await approve()
    await button(p,'Stop analysis').waitFor()
    for(let i=0;i<50 && !release;i++) await new Promise(r=>setTimeout(r,20))
    assert(release)
    await capture(p,dir,'mobile-progress')
    await button(p,'Stop analysis').click()
    release()
    await dialog.waitFor({state:'detached'})
    for (const variant of ['decline','offline','bad-review']) {
      mode=variant
      await open()
      await approve()
      await p.locator('.agentError').waitFor()
      assert(!(await p.locator('.agentError').textContent()).includes('internal detail'))
      assert.equal(await p.locator('iframe.figure').count(),0)
      await p.keyboard.press('Escape')
    }
    await button(p,'History').click()
    assert.equal(await p.locator('.historyRun').count(),2)
    await p.keyboard.press('Escape')
    await button(p,'Sign out of AI agents').click()
    await p.waitForFunction(()=>!document.querySelector('button[aria-label="Sign out of AI agents"]'))
    mode='normal'
    await open()
    await p.locator('input[type=password]').waitFor()
    await button(p,'Use on device').click()
    await settled(p)
    await capture(p,dir,'local')
    assert.equal((await save(p,dir,'local')).calls,0)
    assert.equal(paths.at(-1),'/logout')
    mode='graph'
    await button(p,'New file').click()
    await p.locator('#starter').fill('Explore weighted relationships between F1 and F2 with F3 as strength.')
    await p.locator('input[type=file]').setInputFiles('docs/browser/examples/club.json')
    await dialog.waitFor()
    await p.getByRole('checkbox',{name:/Replace field names/}).check()
    await dialog.locator('input[type=password]').fill(mock.env.FILE_ACCESS_CODE)
    await approve()
    await waitResult()
    assert.equal(await marks(p).count(),112)
    assert.deepEqual(mock.calls.at(-1).data.profile.fields.map(f=>f.name),['F1','F2','F3'])
    assert(!JSON.stringify(mock.calls.at(-1).data.profile).includes('source'))
    const names=p.frameLocator('iframe.figure').locator('[data-direct-label]')
    await names.first().waitFor()
    assert((await names.count())>=1)
    const boxes=await names.evaluateAll(nodes=>nodes.map(n=>n.getBoundingClientRect().toJSON()))
    for (const [i,b] of boxes.entries()){
      assert(b.x>=0 && b.y>=0)
      for(const c of boxes.slice(i+1))assert(c.left>=b.right||c.right<=b.left||c.top>=b.bottom||c.bottom<=b.top)
    }
    await capture(p,dir,'mobile-graph')
    await p.setViewportSize({width:1366,height:860})
    await p.frameLocator('iframe.figure').locator('[data-direct-label]').nth(3).waitFor()
    await capture(p,dir,'graph')
    await button(p,'Sign out of AI agents').click()
    assert.deepEqual(await p.evaluate(()=>[localStorage.length,sessionStorage.length]),[0,0])
    assert.deepEqual([leaks,errors],[[],[]])
    console.log('PASS · Agent UI, explicit consent, no row egress, one-use controls, signed review, local fallback by choice, mobile, follow-up and offline export')
  } catch (e) {
    await p.screenshot({path:join(dir,'debug.png'),fullPage:true}).catch(()=>{})
    console.log('Requests by path',paths,'model calls',mock.calls.length,'unexpected',leaks,'errors',errors)
    throw e
  } finally { mock.db.close() }
})
