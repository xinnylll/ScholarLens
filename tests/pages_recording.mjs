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
// A resize or language switch can rebuild the nested SVG after 120 ms.
// Observe the complete mark set across a quiet interval before measurement
// or a keyboard action. A stable but incorrect rendering still fails.
async function settledMarks(marks, expected) {
  await marks.first().waitFor({state:'attached'})
  await marks.first().evaluate(async (mark,n)=>{
    const doc = mark.ownerDocument
    const deadline = performance.now()+7000
    let first, since, size
    do {
      const list = doc.querySelectorAll('[data-mark]')
      const box = [innerWidth,innerHeight].join('x')
      if (list.length !== n || first !== list[0] || box !== size) {
        since = performance.now()
        first = list[0]
        size = box
      } else if (performance.now()-since>200) return
      await new Promise(resolve=>requestAnimationFrame(resolve))
    } while (performance.now()<deadline)
    throw Error('Incomplete or unstable recorded drawing')
  },expected,{timeout:10000})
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
  const response=await p.goto(url+'#session',{timeout:90000})
  assert.equal(digest(await response.body()),digest(readFileSync('docs/index.html')))
  const tab=label=>p.getByRole('button',{name:label,exact:true})
  async function touchVisible(locator) {
    await locator.scrollIntoViewIfNeeded()
    // Let the outer and sandbox frames finish scrolling before a real touch.
    await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))))
    await locator.tap()
  }
  // Chrome can emit a resize in nested frames during full-page screenshots.
  // Capture active controls at their actual viewport to avoid resetting the drawing.
  const screenshot=async (label,fullPage=false)=>p.screenshot({path:join(dir,label+'.png'),fullPage,animations:'disabled'})
  await p.locator('.recordViewer').waitFor()
  assert.equal(await p.locator('html').getAttribute('lang'),'zh-CN')
  assert.equal(await p.locator('.turnLink').count(),recording.turns.length)
  const switches=p.locator('.sessionLanguage')
  const english=async()=>{
    await switches.click()
    await p.locator('html[lang="en"]').waitFor()
    assert.equal(new URL(p.url()).searchParams.get('lang'),'en')
  }
  const chinese=async()=>{
    await switches.click()
    await p.locator('html[lang="zh-CN"]').waitFor()
    assert.equal(new URL(p.url()).searchParams.has('lang'),false)
  }
  for(const turn of recording.turns){
    const name='q'+turn
    const doc=JSON.parse(readFileSync('docs/'+recordedPath+name+'.json','utf8'))
    const audit=JSON.parse(readFileSync('docs/'+recordedPath+name+'.audit.json','utf8'))
    if(turn>1)await p.locator('.turnLink').nth(turn-1).click()
    await p.locator('.savedFigure iframe[title="录制图表 '+turn+'"]').waitFor()
    const outer=p.frameLocator('.savedFigure iframe')
    const child=outer.frameLocator('iframe')
    const marks=child.locator('[data-mark]')
    async function resetViewer() {
      const old=await p.locator('.savedFigure iframe').elementHandle()
      await tab('Reset view').click()
      // Wait for React to replace the whole subtree before inspecting its child.
      await p.waitForFunction(frame=>!frame.isConnected,old)
      await old.dispose()
      await marks.first().waitFor({state:'attached',timeout:60000})
      await settledMarks(marks,audit.marks)
      assert.equal(await marks.count(),audit.marks)
      await p.locator('.selectionStrip > button').waitFor({state:'detached'})
    }
    await marks.first().waitFor({state:'attached',timeout:60000})
    assert.equal(await marks.count(),audit.marks)
    assert.equal(await p.locator('iframe').getAttribute('sandbox'),'allow-scripts')
    assert.equal(await outer.locator('iframe').getAttribute('sandbox'),'allow-scripts')
    assert.equal(await p.locator('.originalQ p').textContent(),doc.question)
    assert.equal(await p.locator('.recFinding [lang=zh]').textContent(),doc.caption)
    assert(/[一-龥]/.test(await p.locator('.reading').innerText()))
    assert.equal(await p.locator('.conversation .independent a').getAttribute('href'),'#turn-4')
    await p.setViewportSize({width:1440,height:900})
    await waitForPaint(p)
    await p.evaluate(()=>window.scrollTo(0,0))
    await screenshot(name+'-zh-1440',true)
    await english()
    const summary=await p.locator('.reading').innerText()
    if(turn===1) {
      for(const point of [audit.summary.annual.at(0),audit.summary.annual.at(-1)])
        assert(summary.includes((100*point.success/point.total).toFixed(2)+'%'))
    } else if(turn===4){
      assert(summary.includes((100*audit.summary.bins[0].share).toFixed(2)+'%'))
      assert.equal(await p.locator('.recordMeta span').textContent(),'Independent run')
    } else {
      assert(summary.includes(audit.summary.authors+' authors'))
      assert(summary.includes(audit.summary.pairs+' '+(turn===2?'coauthor ':'')+'pairs'))
      if(turn===2)assert(summary.includes(audit.summary.leaders[0].name))
      if(turn===3)await p.locator('.metric-highlights').waitFor()
    }
    for(const [width,height] of [[1440,900],[900,760],[390,844],[360,800],[320,740]]){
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
      await chinese()
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Chinese page overflow '+width)
      await screenshot(name+'-zh-'+width,true)
      await english()
      if(turn===2||turn===3){
        await settledMarks(marks,audit.marks)
        const spec=doc.operators.find(o=>o.op==='graph.louvain')
        const people=doc.tables[spec.table].map(n=>n.author_name)
        const labels=await child.locator('svg text').evaluateAll(els=>els.filter(e=>{
          const b=e.getBoundingClientRect()
          const m=e.getScreenCTM()
          const px=parseFloat(getComputedStyle(e).fontSize)*Math.hypot(m.c,m.d)
          return px>=11 && b.width>0 && b.height>0 && b.top>=-1 && b.left>=-1 &&
            b.bottom<=innerHeight+1 && b.right<=innerWidth+1
        }).map(e=>e.textContent.trim()))
        const count=new Set(labels.filter(v=>people.includes(v))).size
        assert(count>=2,'Missing direct names Q'+turn+' at '+width)
        const overflow=await child.locator('#chart').evaluate(root=>[root,...root.querySelectorAll('*')].filter(el=>
          el.clientWidth>0 && (el===root || /auto|scroll/.test(getComputedStyle(el).overflowX)))
          .reduce((worst,el)=>Math.max(worst,el.scrollWidth-el.clientWidth),0))
        assert(overflow<=3,'Overflowing legend '+width+' '+overflow)
        console.log('Page Q'+turn,width,'visible names',count,'horizontal scroll',overflow)
      }
      if(width===390){
        await p.waitForTimeout(300)
        const m=marks.first()
        await m.focus()
        await p.keyboard.press('Enter')
        await p.locator('.selectionStrip > button').waitFor()
        await p.keyboard.press('Enter')
        await p.locator('.selectionStrip > button').waitFor({state:'detached'})
        if(turn===1) {
          await touchVisible(m)
          await p.locator('.selectionStrip > button').waitFor()
          await touchVisible(p.locator('.selectionStrip > button'))
          await p.locator('.savedTable tbody tr').first().waitFor()
          assert.equal(await p.locator('.savedTable tbody tr').count(),1)
          await touchVisible(tab('Figure'))
          await touchVisible(m)
          await p.locator('.selectionStrip > button').waitFor({state:'detached'})
        }
        await p.evaluate(()=>window.scrollTo(0,0))
      }
    }
    await p.setViewportSize({width:1440,height:900})
    await settledMarks(marks,audit.marks)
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
      const spec=doc.operators.find(o=>o.op==='graph.louvain')
      const nodes=doc.tables[spec.table], edges=doc.tables[spec.edges]
      const who=audit.summary.leaders[0]
      const person=nodes.find(n=>n.author_id===who.id)
      const circles=child.locator('circle[data-mark]')
      const visible=()=>circles.evaluateAll(els=>els.filter(el=>getComputedStyle(el).opacity==='1').map(el=>el.dataset.mark).sort())
      const buttons=child.getByRole('button',{name:/高亮群体/})
      assert.equal(await buttons.count(),audit.summary.communities)
      // Read each chip by ID. Related colors do not need to be distinguished by eye.
      for(const id of new Set(nodes.map(n=>n.community))) {
        const group=buttons.and(child.locator('[aria-label^="高亮群体 '+id+'（"]'))
        const members=nodes.flatMap((n,i)=>n.community===id?[spec.table+':'+i]:[]).sort()
        await group.click()
        assert.equal(await group.getAttribute('aria-pressed'),'true')
        assert.deepEqual(await visible(),members)
        await group.click()
        assert.equal((await visible()).length,nodes.length)
      }
      const input=child.locator('input')
      await input.fill(who.name)
      const ref=spec.table+':'+nodes.indexOf(person)
      assert.deepEqual(await visible(),[ref])
      await child.locator('select').selectOption(who.id)
      await p.getByText('1 selected · View rows',{exact:true}).waitFor()
      const picked=child.locator('[data-mark="'+ref+'"]')
      assert(await picked.evaluate(e=>e.classList.contains('sl-selected')))
      const external=nodes.filter(n=>n.community!==person.community).map(n=>n.author_id)
      const expected=edges.flatMap((e,i)=>
        (e.source===who.id&&external.includes(e.target)||e.target===who.id&&external.includes(e.source))?
          [spec.edges+':'+i]:[]).sort()
      assert.equal(expected.length,who.outside_collaborators)
      const highlights=()=>child.locator('line[data-mark]').evaluateAll(els=>els.filter(el=>
        el.getAttribute('stroke')==='#a04c39'&&Number(el.getAttribute('stroke-opacity'))>.9).map(el=>el.dataset.mark).sort())
      assert.deepEqual(await highlights(),expected)
      await screenshot('name-search')
      await p.locator('.sessionLanguage').click()
      await p.getByText('1 项已选 · 查看原始行',{exact:true}).waitFor()
      assert.deepEqual(await highlights(),expected)
      assert.equal(await input.inputValue(),who.name)
      await screenshot('locate-author')
      await p.locator('.sessionLanguage').click()
      assert.equal(await child.locator('select').inputValue(),who.id)
      await resetViewer()
      await picked.waitFor({state:'attached'})
      await picked.click()
      await p.getByText('1 selected · View rows',{exact:true}).waitFor()
      await p.locator('.selectionStrip > button').click()
      assert.equal(await p.locator('.savedTable tbody th').first().textContent(),String(nodes.indexOf(person)))
      await tab('Figure').click()
      const comparison=p.locator('.reflow')
      await comparison.locator('summary').click()
      const proof=JSON.parse(readFileSync('docs/results/v4-geometry.json','utf8'))
      for(const anchor of await comparison.locator('a img').all()){
        await anchor.scrollIntoViewIfNeeded()
        await anchor.evaluate(el=>el.decode())
        assert.deepEqual(await anchor.evaluate(el=>[el.naturalWidth,el.naturalHeight]),[1100,700])
      }
      const views=v=>proof.versions[v].views.filter(d=>d.q===turn)
      for(const view of views(proof.after)) {
        const {width,height}=view
        await comparison.locator('select').selectOption({label:width+' × '+height})
        const prior=views(proof.before).find(v=>v.width===width&&v.height===height)
        for(const [j,v] of [prior,view].entries()) {
          assert.deepEqual(await comparison.locator('tbody td:nth-child('+(j+2)+')').allTextContents(),[
            (100*v.component_share).toFixed(1)+'%',String(v.direct_names.length),v.horizontal_scroll_px+' px',
            String(v.edge_crossings),String(v.node_edge_occlusion),String(v.label_edge_occlusion),(100*v.ambiguity).toFixed(2)+'%'])
        }
      }
      await comparison.locator('select').selectOption({index:0})
      await screenshot('layout-readback',true)
      await p.setViewportSize({width:360,height:800})
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1))
      await p.setViewportSize({width:1440,height:900})
      await comparison.locator('summary').click()
    }
    if(turn===3){
      const spec=doc.operators.find(o=>o.op==='graph.louvain')
      const nodes=doc.tables[spec.table], edges=doc.tables[spec.edges]
      const paths=child.locator('path[data-mark]')
      const geometry=()=>paths.evaluateAll(list=>list.map(e=>[e.dataset.mark,e.getAttribute('d')]))
      const before=await geometry()
      assert.equal(before.length,edges.length)
      const toggle=child.getByRole('button',{name:'直线',exact:true})
      await toggle.click()
      const direct=await geometry()
      assert.deepEqual(before.map(v=>v[0]),direct.map(v=>v[0]))
      assert(before.every(([,d],i)=>d!==direct[i][1]&&direct[i][1].includes('L')))
      assert.equal(await toggle.getAttribute('aria-pressed'),'true')
      await screenshot('direct')
      await child.getByRole('button',{name:'捆绑',exact:true}).click()
      assert.deepEqual(await geometry(),before)
      const highlighted=()=>paths.evaluateAll(els=>els.filter(e=>Number(e.getAttribute('opacity'))>.95)
        .map(e=>e.dataset.mark).sort())
      const ids=()=>child.locator('.sl-selected').evaluateAll(els=>els.map(e=>e.dataset.mark).sort())
      const incident=key=>edges.flatMap((e,i)=>e.source===key||e.target===key?[spec.edges+':'+i]:[]).sort()
      const leader=audit.summary.leaders[0]
      const ref=spec.table+':'+nodes.findIndex(n=>n.author_id===leader.id)
      const target=child.locator('[data-mark="'+ref+'"]')
      await target.hover()
      assert.deepEqual(await highlighted(),incident(leader.id))
      await toggle.hover()
      await target.focus()
      assert.deepEqual(await highlighted(),incident(leader.id))
      await paths.first().focus()
      assert.deepEqual(await highlighted(),[await paths.first().getAttribute('data-mark')])
      let checked=0
      for(const group of doc.hierarchy.children) {
        const badge=child.getByRole('button',{name:'群'+group.key,exact:true})
        const members=new Set(group.children.map(c=>c.key))
        const expected=group.children.map(c=>spec.table+':'+c.index).sort()
        const external=edges.flatMap((e,i)=>members.has(e.source)!==members.has(e.target)?[spec.edges+':'+i]:[]).sort()
        await badge.focus()
        await p.keyboard.press('Enter')
        await p.getByText(expected.length+' selected · View rows',{exact:true}).waitFor()
        assert.deepEqual(await ids(),expected)
        assert.equal(await badge.getAttribute('aria-pressed'),'true')
        assert.deepEqual(await highlighted(),external)
        checked+=external.length
        if(leader.community===group.key)await screenshot('highlight-group')
        await badge.click()
        await p.locator('.selectionStrip > button').waitFor({state:'detached'})
        assert.deepEqual(await highlighted(),[])
      }
      assert.equal(checked,2*audit.summary.cross_group_pairs)
      console.log('Both endpoints verified for',checked/2,'cross-community ties')
      await resetViewer()
    }
    if(turn===4){
      assert.equal(doc.parent,null)
      assert.deepEqual(doc.selection,{})
      assert.equal(await p.locator('.revision').count(),0)
      const table=doc.design.marks[0].table
      const rows=doc.tables[table], all=[]
      const box=child.locator('textarea[readonly]')
      for(const [i,r] of rows.entries()) {
        const bar=child.locator('[data-mark="'+table+':'+i+'"]')
        if(i===0)await bar.click()
        else{
          await bar.focus()
          await p.keyboard.press(i%2?'Enter':'Space')
        }
        await box.waitFor()
        assert.equal(await box.getAttribute('aria-label'),'第 '+r.tier+' 档的论文 ID，按排名排列')
        const shown=(await box.inputValue()).split('\n')
        assert.deepEqual(shown,JSON.parse(r.paper_ids))
        assert.equal(shown.length,r.paper_count)
        all.push(...shown)
        if(!i)await screenshot('article-ids')
      }
      assert.equal(new Set(all).size,audit.summary.papers)
      assert.equal(all.length,audit.summary.papers)
      console.log('All',all.length,'ordered article IDs verified in the independent question')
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
          assert.deepEqual(cells.slice(0,2).map(s=>s.replaceAll(',','')),[String(old[k]),String(n[k])])
          assert.equal(Number(cells[2].replace('−','-').replaceAll(',','')),n[k]-old[k])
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
      await settledMarks(offlineMarks,audit.marks)
      await offlineMarks.first().press('Enter')
      await offline.frameLocator('iframe').locator('.sl-selected').first().waitFor({state:'attached'})
    }finally{await offline.close()}
    if(turn!==recording.turns.at(-1))await chinese()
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
