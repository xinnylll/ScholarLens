// Run against the project prefix locally or after GitHub Pages has deployed.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import { session, artifacts, prefix, files, recording, recordedPath } from './pages_host.mjs'

const live = process.argv.includes('--live-site')
const dir = join(artifacts, live?'published-session':'local-session')
mkdirSync(dir,{recursive:true})
const digest = raw => createHash('sha256').update(raw).digest('hex')
// A DOM node can exist before the nested sandbox is painted. Inspect rendered pixels.
async function waitForPaint(page) {
  const figure = page.locator('.savedFigure')
  await figure.scrollIntoViewIfNeeded()
  for(let attempt=0;attempt<12;attempt++) {
    const png=await figure.screenshot({animations:'disabled',timeout:12000})
    const pixels=await page.evaluate(async bytes=>{
      const bitmap=await createImageBitmap(new Blob([Uint8Array.from(atob(bytes),c=>c.charCodeAt(0))],{type:'image/png'}))
      const canvas=document.createElement('canvas')
      canvas.width=bitmap.width
      canvas.height=bitmap.height
      const g=canvas.getContext('2d')
      g.drawImage(bitmap,0,0)
      bitmap.close()
      const rgba=g.getImageData(0,0,canvas.width,canvas.height).data
      let total=0
      for(let i=0;i<rgba.length;i+=4)
        if(rgba[i+3]>100 && (rgba[i]+rgba[i+1]+rgba[i+2])<550)total++
      return total
    },png.toString('base64'))
    if(pixels>=100)return pixels
    await page.waitForTimeout(250)
  }
  throw Error('Blank rendering after resize')
}
// The middle of a curved band’s bounding box can be an author, not the band.
// Locate an interior point in frame coordinates and move the real pointer to it.
async function targetBand(page, path) {
  const offset=await path.evaluate(el=>{
    const b=el.getBoundingClientRect()
    for(let y=Math.ceil(b.top+2);y<b.bottom-2;y+=2) {
      for(let x=Math.ceil(b.left+2);x<b.right-2;x+=2) {
        if([0,2,-2].every(t=>document.elementFromPoint(x+t,y)===el && document.elementFromPoint(x,y+t)===el))
          return {x:x-b.left,y:y-b.top}
      }
    }
  })
  const box=await path.boundingBox()
  assert(offset && box,'No unoccluded point on the community band')
  await page.mouse.move(box.x+offset.x,box.y+offset.y)
}

const report = []
await session(live, async(p,ctx,url)=>{
  const errors=[],unexpected=[],seen=[]
  p.on('pageerror', e=>errors.push(e.message.slice(0,140)))
  p.on('console', m=>{if(m.type()==='error')errors.push(m.text().slice(0,140))})
  await ctx.route('**/*',route=>{
    const r=route.request(), u=new URL(r.url())
    if(u.protocol==='file:')return route.continue()
    const name=u.pathname.slice(prefix.length)||'index.html'
    if(u.origin!==new URL(url).origin||!u.pathname.startsWith(prefix)||!files.has(name)||
      r.method()!=='GET'||r.postData()!==null||!/^(\?v=[0-9a-f]{16,64})?$/.test(u.search)) {
      unexpected.push(r.resourceType())
      return route.abort()
    }
    seen.push(name)
    return route.continue()
  })
  const response=await p.goto(url,{timeout:90000})
  assert.equal(digest(await response.body()),digest(readFileSync('docs/index.html')))
  const tab=label=>p.getByRole('button',{name:label,exact:true})
  // Chrome can emit a resize in nested frames during full-page screenshots.
  // Capture active controls at their actual viewport to avoid resetting the drawing.
  const screenshot=async (label,fullPage=false)=>p.screenshot({path:join(dir,label+'.png'),fullPage,animations:'disabled'})
  for(const turn of recording.turns){
    const name='q'+turn
    const doc=JSON.parse(readFileSync('docs/'+recordedPath+name+'.json','utf8'))
    const audit=JSON.parse(readFileSync('docs/'+recordedPath+name+'.audit.json','utf8'))
    if(turn>1)await p.locator('.turnLink').nth(turn-1).click()
    const outer=p.frameLocator('iframe[title="Recorded figure '+turn+'"]')
    const child=outer.frameLocator('iframe')
    const marks=child.locator('[data-mark]')
    await marks.first().waitFor({state:'attached',timeout:60000})
    assert.equal(await marks.count(),audit.marks)
    assert.equal(await p.locator('iframe').getAttribute('sandbox'),'allow-scripts')
    assert.equal(await outer.locator('iframe').getAttribute('sandbox'),'allow-scripts')
    assert.equal(await p.locator('.originalQ p').textContent(),doc.question)
    assert.equal(await p.locator('.recFinding [lang=zh]').textContent(),doc.caption)
    const summary=await p.locator('.reading').innerText()
    if(turn===1) {
      for(const point of [audit.summary.annual.at(0),audit.summary.annual.at(-1)])
        assert(summary.includes((100*point.success/point.total).toFixed(2)+'%'))
    } else {
      assert(summary.includes(audit.summary.authors+' authors'))
      assert(summary.includes(audit.summary.pairs+' '+(turn===2?'coauthor ':'')+'pairs'))
      if(turn===2)assert(summary.includes(audit.summary.leaders[0].name))
      if(turn===3)await p.locator('.metric-highlights').waitFor()
    }
    for(const [width,height] of [[1440,900],[900,760],[390,844],[360,800]]){
      await p.setViewportSize({width,height})
      await p.evaluate(()=>document.fonts.ready)
      await child.locator('#chart').evaluate(async e=>{
        await document.fonts.ready
        await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))
      })
      await p.waitForTimeout(250)
      const painted=await waitForPaint(p)
      await p.evaluate(()=>window.scrollTo(0,0))
      assert(painted>0)
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Page overflow '+width)
      assert.equal(await marks.count(),audit.marks)
      assert.equal(await p.locator('[role=alert]').count(),0)
      await screenshot(name+'-'+width,true)
      if(width===390){
        await p.waitForTimeout(300)
        const m=marks.first()
        await m.focus()
        await p.keyboard.press('Enter')
        await p.locator('.selectionStrip > button').waitFor()
        await p.keyboard.press('Enter')
        await p.locator('.selectionStrip > button').waitFor({state:'detached'})
        if(turn===1) {
          await m.tap()
          await p.locator('.selectionStrip > button').waitFor()
          await p.locator('.selectionStrip > button').tap()
          assert.equal(await p.locator('.savedTable tbody tr').count(),1)
          await tab('Figure').tap()
          await m.tap()
          await p.locator('.selectionStrip > button').waitFor({state:'detached'})
        }
        await p.evaluate(()=>window.scrollTo(0,0))
      }
    }
    await p.setViewportSize({width:1440,height:900})
    await p.waitForTimeout(350)
    const sample=marks.first()
    await sample.focus()
    await p.keyboard.press('Enter')
    await p.getByText('1 selected · View rows',{exact:true}).waitFor()
    const [table,row]=(await sample.getAttribute('data-mark')).split(':')
    await p.locator('.selectionStrip > button').click()
    assert.equal(await p.locator('.tableControls select').inputValue(),table)
    assert.equal(await p.locator('.savedTable tbody th').first().textContent(),row)
    await tab('Code').click()
    assert.equal(await p.locator('.rendererText').textContent(),doc.code)
    await tab('Activity').click()
    assert.equal(await p.locator('.activityLog tbody tr').count(),3)
    await screenshot(name+'-activity')
    await p.getByText('Inspect flags, metrics and encoding checks',{exact:true}).click()
    const evidence=p.locator('.activity-metrics')
    for(const v of doc.checks.views) {
      await evidence.getByLabel('Measured viewport').selectOption({label:v.width+' × '+v.height})
      assert.deepEqual(await evidence.locator('.metric-flags span').allTextContents(),v.issues.map(s=>s.replaceAll('_',' ')))
    }
    await tab('Figure').click()
    assert.equal(await child.locator('.sl-selected').count(),1)
    await sample.focus()
    await p.keyboard.press('Enter')
    await p.locator('.selectionStrip > button').waitFor({state:'detached'})
    if(turn===1){
      const [key,ids]=Object.entries(audit.selection)[0]
      for(const [i,n] of ids.entries()){
        await child.locator('[data-mark="'+key+':'+n+'"]').click({modifiers:i?['Shift']:[]})
        await p.getByText((i+1)+' selected · View rows',{exact:true}).waitFor()
      }
      await screenshot('real-selection')
    }
    if(turn===2) {
      const name=doc.tables.active_authors[0].name
      const input=child.getByRole('searchbox')
      await input.fill(name)
      await child.locator('button').filter({hasText:name}).first().click()
      await p.getByText('1 selected · View rows',{exact:true}).waitFor()
      assert.equal(await child.locator('[data-mark="active_authors:0"].sl-selected').count(),1)
      const graph=child.locator('svg g').first()
      const initial=await graph.getAttribute('transform')
      await child.getByRole('button',{name:'放大',exact:true}).click()
      assert.notEqual(await graph.getAttribute('transform'),initial)
      await screenshot('find-and-zoom')
      await tab('Reset view').click()
      await child.locator('[data-mark]').first().waitFor({state:'attached'})
      await p.locator('.selectionStrip > button').waitFor({state:'detached'})
    }
    if(turn===3){
      const paths=child.locator('path[data-mark]')
      const geometry=()=>paths.evaluateAll(list=>list.map(e=>[e.dataset.mark,e.getAttribute('d')]))
      const before=await geometry()
      assert.equal(before.length,doc.tables.coauthor_links.length)
      const toggle=child.getByRole('button',{name:'直连对照'})
      await toggle.click()
      const direct=await geometry()
      assert.deepEqual(before.map(v=>v[0]),direct.map(v=>v[0]))
      assert(before.every(([k,path],i)=>path!==direct[i][1]&&direct[i][1].includes('L')))
      await screenshot('direct')
      await child.getByRole('button',{name:'恢复束线'}).click()
      assert.deepEqual(await geometry(),before)
      const group=doc.hierarchy.children[0]
      const band=child.getByRole('button',{name:'高亮社群 '+group.key+' 的跨群合作',exact:true})
      const members=new Set(group.children.map(c=>c.key))
      const external=doc.tables.coauthor_links.flatMap((e,i)=>
        members.has(e.source)!==members.has(e.target)?['coauthor_links:'+i]:[]).sort()
      const highlighted=()=>paths.evaluateAll(els=>els
        .filter(e=>Number(e.getAttribute('opacity'))>.95).map(e=>e.dataset.mark).sort())
      assert(external.length>0 && external.length<before.length)
      await targetBand(p,band.locator('path'))
      assert.deepEqual(await highlighted(),external)
      // Leave the band inside the SVG. Chromium retains :hover in an inactive nested frame.
      const svg=await child.locator('svg').first().boundingBox()
      await p.mouse.move(svg.x+9,svg.y+9)
      assert.deepEqual(await highlighted(),[])
      await band.focus()
      await p.keyboard.press('Enter')
      const ids=group.children.map(c=>'active_authors:'+c.index).sort()
      await p.getByText(ids.length+' selected · View rows',{exact:true}).waitFor()
      assert.deepEqual(await child.locator('.sl-selected').evaluateAll(els=>els.map(e=>e.dataset.mark).sort()),ids)
      assert.equal(await band.getAttribute('aria-pressed'),'true')
      assert.deepEqual(await highlighted(),external)
      console.log('Matched',ids.length,'members and',external.length,'cross-community links by ID')
      await screenshot('highlight-group')
      await tab('Reset view').click()
      await child.locator('[data-mark]').first().waitFor({state:'attached'})
      await p.locator('.selectionStrip > button').waitFor({state:'detached'})
    }
    if(turn===3) {
      const previous=JSON.parse(readFileSync('docs/'+recordedPath+'q2.json','utf8'))
      assert.deepEqual(previous.tables,doc.tables)
      const layout=p.getByLabel('Compare saved metrics')
      await layout.getByRole('button',{name:'Metrics'}).click()
      for(const view of doc.checks.views){
        const old=previous.checks.views.find(v=>v.width===view.width&&v.height===view.height).network
        await layout.getByLabel('Measured viewport').selectOption({label:view.width+' × '+view.height})
        const n=view.network
        assert.equal(n.baseline_id,previous.id)
        const values=label=>layout.getByRole('row',{name:new RegExp('^'+label)}).locator('td').allTextContents()
        for(const [label,k] of [['Edge crossings','edge_crossings'],['Node–edge occlusions','node_edge_occlusion']]){
          const cells=await values(label)
          assert.deepEqual(cells.slice(0,2),[String(old[k]),String(n[k])])
          assert.equal(Number(cells[2].replace('−','-')),n[k]-old[k])
        }
        assert.equal((await values('Ambiguous length'))[1],parseFloat((n.ambiguity*100).toFixed(2))+'%')
        assert.equal(await layout.locator('.ink-check b').first().innerText(),parseFloat((n.ink_pixels/old.ink_pixels).toFixed(3))+'×')
      }
      await screenshot('comparison',true)
    }
    if(turn===2){
      const [expanded]=await Promise.all([p.waitForEvent('popup'),p.getByLabel('Open full-size figure').click()])
      try{
        await expanded.waitForLoadState()
        assert.equal(await expanded.evaluate(()=>window.opener===null),true)
        const marks=expanded.frameLocator('iframe').locator('[data-mark]')
        await marks.first().waitFor({state:'attached',timeout:60000})
        assert.equal(await marks.count(),audit.marks)
        await expanded.screenshot({path:join(dir,'full-size.png')})
      }finally{await expanded.close()}
    }
    const [download] = await Promise.all([p.waitForEvent('download'),p.getByLabel('Download offline figure').click()])
    const dest=join(dir,name+'.html')
    await download.saveAs(dest)
    assert.equal(digest(readFileSync(dest)),recording.files[name+'.html'])
    const offline=await p.context().browser().newPage({offline:true})
    try {
      await offline.goto(pathToFileURL(dest).href)
      const offlineMarks=offline.frameLocator('iframe').locator('[data-mark]')
      await offlineMarks.first().waitFor({state:'attached',timeout:12000})
      assert.equal(await offlineMarks.count(),audit.marks)
      await offlineMarks.first().focus()
      await offline.keyboard.press('Enter')
      await offline.frameLocator('iframe').locator('.sl-selected').first().waitFor({state:'attached'})
    }finally{await offline.close()}
    report.push({turn,marks:audit.marks,offline:true,sha256:recording.files[name+'.html']})
    console.log('Recorded turn',turn,'verified original question,',audit.marks,'marks, selected row, program, activity, portable figure')
  }
  assert(!seen.some(s=>s.endsWith('worker.js')||s.endsWith('.wasm')),'File engine loaded during playback')
  await p.locator('.openFiles').click()
  await p.getByText('Browser analysis ready',{exact:true}).waitFor({timeout:150000})
  assert.match(await p.locator('.intro').innerText(),/Rule-based analysis/)
  await p.locator('#starter').fill('A private draft remains in this tab')
  await p.getByLabel('Recorded agent session',{exact:true}).click()
  await p.locator('.recordViewer').waitFor()
  await p.locator('.openFiles').click()
  assert.equal(await p.locator('#starter').inputValue(),'A private draft remains in this tab')
  await tab('Guide').click()
  await p.getByRole('dialog').waitFor()
  await p.goBack()
  await p.locator('.recordViewer').waitFor()
  await p.locator('dialog[open]').waitFor({state:'detached'})
  assert.equal(await p.getByRole('banner').count(),1)
  assert.equal(await p.locator('#starter').isVisible(),false)
  await p.goForward()
  await p.getByRole('dialog').waitFor()
  await tab('Close').click()
  assert.equal(await p.locator('#starter').inputValue(),'A private draft remains in this tab')
  if(!live) {
    // A valid JSON response with modified bytes must not silently open another study.
    await p.route('**/q1.json?*',route=>route.fulfill({
      contentType:'application/json',body:readFileSync('docs/'+recordedPath+'q1.json','utf8')+' '
    }),{times:1})
    await p.getByLabel('Recorded agent session',{exact:true}).click()
    await p.getByRole('alert').filter({hasText:'could not be verified'}).waitFor()
    assert.equal(await p.locator('.recordViewer').count(),0)
    await tab('Try again').click()
    await p.locator('.recordViewer').waitFor()
  }
  assert.deepEqual(unexpected,[])
  assert.deepEqual(errors,[])
  writeFileSync(join(dir,'report.json'),JSON.stringify({url,report,unexpected,errors},null,2))
},{hasTouch:true})
