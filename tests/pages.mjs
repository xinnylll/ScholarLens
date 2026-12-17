// Same checks against the project subpath on loopback and the deployed Pages site.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { session, files, artifacts, prefix, manifest } from './pages_host.mjs'
import { inputs,input,button,settled,visible,marks,capture,upload,save,receipt,offline,follow,clear,digest } from './pages_actions.mjs'

const live = process.argv.includes('--live-site')
const tag = live?'live':'local'
const dir = join(artifacts,tag)
mkdirSync(dir,{recursive:true})
execFileSync('python',['-X','utf8','-m','tests.file_examples'])
const checked = []
await session(live,async(p,context,url)=>{
  const origin = new URL(url).origin
  const errors=[], requests=[], unexpected=[]
  p.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,160))})
  p.on('pageerror',e=>errors.push(e.message.slice(0,160)))
  await context.route('**/*', async route=>{
    const req=route.request(),u=new URL(req.url())
    const name=u.pathname.slice(prefix.length)||'index.html'
    if (u.origin!==origin || !u.pathname.startsWith(prefix) || !files.has(name) ||
      req.method()!=='GET' || req.postData()!==null || !/^(\?v=[a-f0-9]{16,64})?$/.test(u.search)) {
      unexpected.push([req.method(),req.resourceType()])
      return route.abort()
    }
    requests.push(name)
    await route.continue()
  })
  try {
    const start=Date.now()
    const loaded=await p.goto(url+'#files',{timeout:90000})
    assert.equal(loaded.status(),200)
    assert.equal(digest(await loaded.body()),digest(readFileSync('docs/index.html')))
    await p.getByText('Browser analysis ready',{exact:true}).or(p.locator('.notice')).waitFor({timeout:150000})
    await visible(p,'.pick')
    const startup=Date.now()-start
    console.log(tag,'engine ready',startup,'ms')
    await capture(p,dir,'home')
    await button(p,'Guide').click()
    await p.getByRole('dialog').getByText('Check the evidence').waitFor()
    await p.keyboard.press('Escape')
    // Real example buttons. The remainder of the suite opens bytes in the file chooser.
    for (const [key,name,method,sheet] of inputs.slice(0,3)) {
      if (await p.locator('.result').count()) await button(p,'New file').click()
      await p.locator('.sample').nth(checked.filter(k=>k!=='species').length).click()
      if (sheet) { await visible(p,'dialog[open]'); await button(p,sheet).click() }
      await settled(p)
      await capture(p,dir,key)
      const doc=await receipt(p,dir,key,method,input(name))
      checked.push(key)
      await offline(context,await save(p,dir,key,'html'),doc)
      if (key==='penguins') {
        await follow(p,'按 species 比较 body_mass_g 的中位数')
        const second=await receipt(p,dir,'species','compare',input(name))
        assert.equal(second.parent,doc.id)
        checked.push('species')
      }
    }
    const loadedCount=requests.length
    await context.setOffline(true)
    for (const [key,name,method,sheet] of inputs.slice(3)) {
      if (key==='legacy') {
        await button(p,'History').click()
        await button(p,'Remove penguins.csv').click()
        await button(p,'Remove file').click()
        await p.locator('.historyFile').first().waitFor()
        assert.equal(await button(p,'Remove penguins.csv').count(),0)
        await button(p,'Close').click()
      }
      await upload(p,input(name),sheet)
      await capture(p,dir,key)
      await receipt(p,dir,key,method,input(name))
      checked.push(key)
    }
    assert.equal(requests.length,loadedCount,'Processing local files triggered an HTTP request')
    await context.setOffline(false)
    await clear(p)
    assert.deepEqual(unexpected,[])
    assert.deepEqual(errors,[])
    assert.equal(context.serviceWorkers().length,0)
    console.log('No HTTP for private inputs, three offline figures checked. UI errors',errors.length)
    writeFileSync(join(dir,'browser.json'),JSON.stringify({startup,requests,errors,unexpected,checked},null,2))
  } catch(e) {
    await p.screenshot({path:join(dir,'failure.png'),fullPage:true}).catch(()=>{})
    console.error('Progress',checked, 'Unexpected requests',unexpected,'Errors',errors.slice(-4))
    throw e
  }
})
execFileSync('python',['-X','utf8','-m','tests.pages_audit',tag,...checked],{stdio:'inherit'})
