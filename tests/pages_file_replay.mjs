// Exercise the distribution at its actual hostname. In local mode every URL,
// including the GitHub URL, is served only from the loopback test server.
import assert from 'node:assert/strict'
import {mkdirSync, readFileSync} from 'node:fs'
import {join} from 'node:path'
import {artifacts, fileRuns, fileManifest, files, prefix, production, session} from './pages_host.mjs'
import {button, capture, digest, marks, settled, synthetic} from './pages_actions.mjs'

const live = process.argv.includes('--live-site')
const dir = join(artifacts,live?'published-file-runs':'test-file-runs')
const preview = JSON.parse(readFileSync('pages/file-access.json','utf8')).audience === 'owner'
mkdirSync(dir,{recursive:true})
await session(live,async(p,ctx,url)=>{
  const outgoing = [], failures = [], requested = []
  let damageRecord = false
  p.on('pageerror',err=>failures.push(err.name))
  await ctx.route('**/*',async route=>{
    const req=route.request(), u=new URL(req.url())
    const name=u.pathname.slice(prefix.length) || 'index.html'
    if(u.origin!==new URL(production).origin || !u.pathname.startsWith(prefix) || !files.has(name)
        || req.method()!=='GET' || u.search && !/^\?v=[a-f0-9]+$/.test(u.search)) {
      outgoing.push([u.origin, req.method()])
      return route.abort()
    }
    requested.push(name)
    if (damageRecord && name===fileRuns+'csv.json') {
      return route.fulfill({status:200,contentType:'application/json',body:'{"title":"wrong"}'})
    }
    if (live) return route.continue()
    const response=await route.fetch({url:url+name+u.search, maxRedirects:0, timeout:60000})
    await route.fulfill({response})
  })
  try {
    const page = await p.goto(production+'#live',{timeout:90000})
    assert.equal(digest(await page.body()),digest(readFileSync('docs/index.html')))
    await p.getByText('Browser analysis ready',{exact:true}).waitFor({timeout:150000})
    assert(!requested.some(n=>n.startsWith(fileRuns)))
    await capture(p,dir,'landing')
    await p.locator('a[href="#file-run/csv"]').click()
    for (const [type,entry] of Object.entries(fileManifest.files)) {
      if(type!=='csv') await p.locator('.runLinks [href="#file-run/'+type+'"]').click()
      const data = JSON.parse(readFileSync('docs/'+fileRuns+type+'.json','utf8'))
      await p.getByRole('heading',{name:data.title,exact:true}).waitFor({timeout:30000})
      await marks(p).first().waitFor({state:'attached'})
      assert.equal(await marks(p).count(),data.checks.marks)
      assert.equal(await p.locator('.roleNote').count(),4)
      assert.equal(await p.locator('.finding').innerText(),data.caption)
      assert.equal(await p.locator('.runDownloads button').count(),3)
      const expected=new Set(data.spotlight.indices.flatMap(i=>data.file.members[data.spotlight.table][i]))
      await p.locator('.quickPick').click()
      await p.frameLocator('iframe.figure').locator('.sl-selected').first().waitFor({state:'attached'})
      const refs=[...expected].map(i=>data.file.positions[i]).sort((a,b)=>a-b).join(', ')
      assert.equal(await p.locator('.rowRefs').innerText(),'Source positions '+refs)
      await button(p,'Clear').click()
      await capture(p,dir,type)
      await p.setViewportSize({width:375,height:800})
      await p.frameLocator('iframe.figure').locator('svg[width^="3"]').first().waitFor()
      await capture(p,dir,type+'-mobile')
      await p.setViewportSize({width:1440,height:900})
      for(const [label,hash] of [
        ['Source file',entry.source_sha256],
        ['Interactive HTML',entry.html_sha256],
        ['Analysis record',entry.json_sha256],
      ]) {
        const [dl]=await Promise.all([p.waitForEvent('download',{timeout:50000}),button(p,label).click()])
        const target=join(dir,dl.suggestedFilename())
        await dl.saveAs(target)
        assert.equal(digest(readFileSync(target)),hash)
      }
    }
    if (!live) {
      damageRecord=true
      await p.locator('.runLinks [href="#file-run/csv"]').click()
      await p.getByRole('alert').filter({hasText:/verified/}).waitFor()
      assert.equal(await p.locator('iframe.figure').count(),0)
    }
    await p.locator('.pageHead nav a[href="#live"]').click()
    await p.locator('#starter').fill('Compare median sales by city')
    await p.locator('input[type=file]').setInputFiles(synthetic('private.csv','city,sales\nA,12\nA,14\nB,20\nB,22\n'))
    const dialog=p.getByRole('dialog')
    await dialog.locator('.shareTable').waitFor()
    assert.equal(await dialog.locator('input[type=password]').count(),preview?0:1)
    assert.equal(await button(dialog,'Run AI analysis').count(),preview?0:1)
    await capture(p,dir,'approved-fields')
    await button(dialog,'Use on device').click()
    await settled(p)
    assert.equal(await p.locator('.agentBadge').count(),0)
    assert.deepEqual([outgoing,failures],[[],[]])
    console.log('PASS · '+(live?'GitHub Pages':'simulated production origin')+', '+(preview?'private preview':'code required')+
      ', 3 recorded figures, mark selection and row references, 9 SHA-256 downloads, no third-party traffic')
  } catch(e) {
    await p.screenshot({path:join(dir,'debug.png'),fullPage:true}).catch(()=>{})
    console.log('Unexpected requests',outgoing,'errors',failures)
    throw e
  }
})
