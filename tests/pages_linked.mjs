// Public records only. No API, personal uploads, emulated replies or on-demand models.
import assert from 'node:assert/strict'
import {mkdirSync,readFileSync} from 'node:fs'
import {join} from 'node:path'
import {session,artifacts,files,prefix,recordedPath} from './pages_host.mjs'
import {capture,button,digest} from './pages_actions.mjs'

const live=process.argv.includes('--live-site')
const dir=join(artifacts, live?'paired-published':'paired')
mkdirSync(dir,{recursive:true})
const load=turn=>JSON.parse(readFileSync('docs/'+recordedPath+'q'+turn+'.json'))
const doc=load(2), rev=load(3)
assert.deepEqual(doc.tables,rev.tables)
const specs=doc.design.marks, table=specs[0].table, rows=doc.tables[table]
const label=specs[0].labelField, values=rows.map(x=>x[label])
const selected=values.findIndex((v,i)=>i>=10 && values.filter(k=>k.includes(v)).length===1)
assert(selected>=10)

await session(live, async(p,ctx,url)=>{
  const errors=[], outgoing=[]
  let damaged=false
  p.on('pageerror',e=>errors.push(e.message.slice(0,130)))
  p.on('console',m=>{if(m.type()==='error') errors.push(m.text().slice(0,120))})
  await ctx.route('**/*',r=>{
    const req=r.request(), u=new URL(req.url()), name=u.pathname.slice(prefix.length)||'index.html'
    if (u.origin!==new URL(url).origin||!u.pathname.startsWith(prefix)||req.method()!=='GET'||!files.has(name)) {
      outgoing.push([req.method(),u.origin])
      return r.abort()
    }
    if (damaged && name===recordedPath+'q3.embed.html') {
      return r.fulfill({contentType:'text/html',body:readFileSync('docs/'+name,'utf8')+' '})
    }
    return r.continue()
  })
  const plot=i=>p.locator('.linkedPlot').nth(i)
  const inner=i=>plot(i).frameLocator('iframe').frameLocator('iframe')
  const mark=(i,key,index)=>inner(i).locator('[data-mark="'+key+':'+index+'"]')
  const awaitBoth=async()=>{
    for(const i of [0,1]) {
      await mark(i,table,0).waitFor({state:'attached',timeout:60000})
      assert.equal(await inner(i).locator('[data-mark]').count(),doc.checks.marks)
    }
  }
  try {
    const res=await p.goto(url+'?lang=en#turn-3',{timeout:90000})
    assert.equal(digest(await res.body()),digest(readFileSync('docs/index.html')))
    await p.locator('.openComparison').click()
    await awaitBoth()
    await p.locator('.metric-highlights').waitFor()
    for(const sel of ['.linkedSurface iframe','.linkedSurface'])assert.equal(await p.locator(sel).count(),2)
    assert.equal(await p.locator('.linkedSurface iframe').first().getAttribute('sandbox'),'allow-scripts')
    const [a,b]=await Promise.all([0,1].map(i=>plot(i).boundingBox()))
    assert(a.x+a.width<b.x && Math.abs(a.y-b.y)<1)
    await capture(p,dir,'pair')
    await mark(0,table,selected).press('Enter')
    const row=p.locator('.linkedRows tr[aria-selected=true]')
    await row.waitFor()
    assert.equal(Number(await row.getAttribute('data-index')),selected)
    await inner(1).locator('.sl-selected[data-mark="'+table+':'+selected+'"]').waitFor({state:'attached'})
    await p.getByRole('searchbox',{name:'Filter rows'}).fill(values[selected])
    assert.equal(await p.locator('.linkedRows tbody tr').count(),1)
    await button(p,'Locate row '+selected).click()
    for(const i of [0,1])await inner(i).locator('.sl-selected').first().waitFor({state:'attached'})
    await capture(p,dir,'linked')
    await button(p,'Clear').click()
    await mark(1,specs[1].table,0).press('Enter')
    await row.waitFor()
    assert.equal(await p.locator('.linkedRows select').inputValue(),specs[1].table)
    await inner(0).locator('.sl-selected[data-mark="'+specs[1].table+':0"]').waitFor({state:'attached'})
    await button(p,'Metrics').click()
    for(const view of rev.checks.views) {
      await p.getByLabel('Measured viewport').selectOption({label:view.width+' × '+view.height})
      const prior=doc.checks.views.find(d=>d.width===view.width)
      for(const [label,field] of [['Edge crossings','edge_crossings'],['Node–edge occlusions','node_edge_occlusion']]) {
        const cells=p.getByRole('row',{name:new RegExp(label)}).locator('td')
        assert.deepEqual((await cells.allTextContents()).slice(0,2),[prior.network[field],view.network[field]].map(String))
      }
    }
    await button(p,'Reset both').click()
    await awaitBoth()
    const initial=await p.locator('.linkedSurface').evaluateAll(nodes=>nodes.map(n=>Number(n.dataset.draw)))
    await p.setViewportSize({width:390,height:844})
    await p.locator('.sessionLanguage').click()
    await p.locator('html[lang="zh-CN"]').waitFor()
    await p.waitForFunction(initial=>[...document.querySelectorAll('.linkedSurface')].every(
      (el,i)=>Number(el.dataset.draw)>initial[i]), initial)
    await awaitBoth()
    for(const i of [0,1]) {
      const side=plot(i).locator('iframe')
      await side.scrollIntoViewIfNeeded()
      const pixels=await side.screenshot({animations:'disabled'})
      const painted=await p.evaluate(async data=>{
        const bytes=Uint8Array.from(atob(data),ch=>ch.charCodeAt(0))
        const bitmap=await createImageBitmap(new Blob([bytes],{type:'image/png'}))
        const ctx=new OffscreenCanvas(bitmap.width,bitmap.height).getContext('2d')
        ctx.drawImage(bitmap,0,0)
        const rgba=ctx.getImageData(0,0,bitmap.width,bitmap.height).data
        bitmap.close()
        let ink=0
        for(let j=0;j<rgba.length;j+=4)if(rgba[j]+rgba[j+1]+rgba[j+2]<500)ink++
        return ink
      },pixels.toString('base64'))
      assert(painted>140,'Missing mobile figure '+i)
    }
    await p.evaluate(()=>window.scrollTo(0,0))
    await capture(p,dir,'mobile')
    assert.deepEqual([errors,outgoing],[[],[]])
    if(!live){
      damaged=true
      await p.reload()
      await p.locator('.linkedSurface [role=alert]').waitFor()
      assert.equal(await plot(1).locator('iframe').count(),0)
      assert.equal(await plot(0).locator('[role=alert]').count(),0)
    }
    console.log('PASS · Paired view, bidirectional selections, table filter, three matched viewports, resize, reset and isolation')
  } catch(e) {
    console.log('Errors',errors,'Unexpected requests',outgoing)
    await p.screenshot({path:join(dir,'debug.png'),fullPage:true}).catch(()=>{})
    throw e
  }
})
