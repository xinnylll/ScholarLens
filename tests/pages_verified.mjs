// Current live run reader. Keep all HTTP GETs on the public static allowlist.
import assert from 'node:assert/strict'
import {mkdirSync,readFileSync} from 'node:fs'
import {join} from 'node:path'
import {session,artifacts,files,prefix,currentPath,current} from './pages_host.mjs'
import {capture,button,digest} from './pages_actions.mjs'

const live=process.argv.includes('--live-site')
const dir=join(artifacts, live?'verified-published':'verified')
mkdirSync(dir,{recursive:true})
const load=n=>JSON.parse(readFileSync('docs/'+currentPath+'q'+n+'.json'))
const [annual,network,next]=[1,2,3].map(load)
assert.deepEqual(network.tables,next.tables)
const table=network.operators.find(o=>o.op==='graph.louvain').table
const first=annual.contract.targets[0].table
const filterKey=network.tables[table][0].name
await session(live, async(p,ctx,url)=>{
  const errors=[], outgoing=[], fetched=[]
  p.on('request',r=>{
    const file=new URL(r.url()).pathname
    if(file.includes(currentPath)) fetched.push(file)
  })
  let corrupt=''
  p.on('pageerror',e=>errors.push(e.message.slice(0,130)))
  await ctx.route('**/*',r=>{
    const req=r.request(), u=new URL(req.url()), name=u.pathname.slice(prefix.length)||'index.html'
    if (u.origin!==new URL(url).origin||!u.pathname.startsWith(prefix)||req.method()!=='GET'||!files.has(name)) {
      outgoing.push([req.method(),u.origin])
      return r.abort()
    }
    if (corrupt && name===currentPath+corrupt)
      return r.fulfill({contentType:'application/json',body:readFileSync('docs/'+name,'utf8')+' '})
    return r.continue()
  })
  const inner=(sel='.verifiedPlot',i=0)=>p.locator(sel).nth(i).frameLocator('iframe').frameLocator('iframe')
  const selected=(name,index)=>'[data-mark="'+name+':'+index+'"]'
  async function ready(doc) {
    await p.getByRole('heading',{name:doc.title,exact:true}).waitFor({timeout:45000})
    const marks=inner().locator('[data-mark]')
    await marks.first().waitFor({state:'attached',timeout:60000})
    assert.equal(await marks.count(),doc.checks.marks)
    assert.equal(await p.locator('.verifiedPlot iframe').getAttribute('sandbox'),'allow-scripts')
    assert.equal(await p.locator('.verifiedCaption').innerText(),doc.caption)
  }
  try {
    const res=await p.goto(url,{timeout:90000})
    assert.equal(digest(await res.body()),digest(readFileSync('docs/index.html')))
    await ready(annual)
    assert.match(await p.locator('.openFiles').innerText(),/无 key 离线演示/)
    const navigation=p.locator('.verifiedSession aside')
    assert.equal(await navigation.locator('[aria-current="step"]').getAttribute('href'),'#v5-1')
    assert.equal(await navigation.locator('a[data-turn]').count(),3)
    for(const control of ['重置','筛选数据','检验过程'])assert(await p.getByRole('button',{name:control,exact:true}).isVisible())
    await capture(p,dir,'first',1)
    const recorded=network.selection[first]
    await p.locator('.savedSelection').click()
    const selectedMarks=inner().locator('.sl-selected[data-mark]')
    await inner().locator('.sl-selected'+selected(first,recorded[0])).waitFor({state:'attached'})
    assert.deepEqual((await selectedMarks.evaluateAll(ns=>ns.map(n=>n.dataset.mark))).sort(),
      recorded.map(i=>first+':'+i).sort())
    const chosenRows=p.locator('.linkedRows tr[aria-selected=true]')
    assert.deepEqual(await chosenRows.evaluateAll(ns=>ns.map(n=>Number(n.dataset.index))),recorded)
    await capture(p,dir,'original-selection',1)
    await p.locator('.verifiedPlot nav button').nth(1).click()
    await inner().locator(selected(first,0)).press('Enter')
    const controls=p.locator('.verifiedPlot nav button')
    await controls.nth(1).click()
    await p.locator('.linkedRows tr[aria-selected=true][data-index="0"]').waitFor()
    await controls.nth(2).click()
    const counts=p.locator('.inspection .checkedTable')
    assert.equal(await counts.count(),annual.contract.targets.length)
    await counts.first().locator('summary').click()
    assert.equal(await counts.first().locator('summary b').innerText(),String(annual.contract.targets[0].count))
    const measured=annual.checks.views.map(v=>String(v.bindings.find(b=>b.table===first).visible))
    assert.deepEqual(await counts.first().locator('.observedCount b').allInnerTexts(),measured)
    const stats=await counts.first().locator('dl').innerText()
    assert.match(stats,/空值/)
    for(const [channel,field] of Object.entries(annual.contract.targets[0].channels))
      assert(stats.includes(field+' → '+channel))
    await p.locator('.inspection details').last().locator('summary').click()
    const program=await p.locator('.inspection pre').last().textContent()
    assert.equal(program,annual.code)
    assert.ok((await p.locator('.inspection').textContent()).includes(Object.values(annual.queries)[0]))
    const [offline]=await Promise.all([p.waitForEvent('download',{timeout:60000}),
      p.locator('.verifiedPlot nav a[download]').click()])
    assert.equal(digest(readFileSync(await offline.path())),current.files['q1.html'])
    await controls.nth(2).click()
    await p.locator('a[href="#v5-2"]').first().click()
    await ready(network)
    assert.equal(await p.locator('.savedSelection').count(),0)
    assert.match(await p.locator('.verifiedTitle').innerText(),/含优化建议/)
    await capture(p,dir,'network',1)
    await controls.nth(1).click()
    const linked=p.locator('.linkedRows')
    await inner().locator(selected(table,0)).press('Enter')
    await linked.locator('tr[aria-selected=true][data-index="0"]').waitFor()
    await linked.getByRole('searchbox').fill(filterKey)
    assert.equal(await linked.locator('tbody tr').count(),1)
    await p.locator('a[href="#v5-3"]').first().click()
    await ready(next)
    await capture(p,dir,'next',1)
    const wires=inner().locator('path[data-mark]')
    // Focus and hover may raise a path in SVG paint order. Compare by row identity.
    const paths=()=>wires.evaluateAll(nodes=>nodes.map(x=>[x.dataset.mark,x.getAttribute('d')]).sort())
    // The recorded frame redraws 120ms after a resize. Wait for two quiet cycles
    // so restoring the layout is measured within one viewport, even on cold load.
    await p.locator('.linkedSurface').evaluate(async el=>{
      await document.fonts.ready
      await new Promise(resolve=>{
        let timer
        function latest(){
          clearTimeout(timer)
          timer=setTimeout(()=>{observer.disconnect();resolve()},260)
        }
        const observer=new MutationObserver(latest)
        observer.observe(el,{attributes:true,attributeFilter:['data-draw']})
        latest()
      })
    })
    const initial=await paths()
    assert.equal(initial.length,network.tables[network.operators[0].edges].length)
    const toggle=inner().locator('button').first()
    await toggle.click()
    assert.equal(await toggle.getAttribute('aria-pressed'),'true')
    const straight=await paths()
    assert.deepEqual(straight.map(x=>x[0]),initial.map(x=>x[0]))
    assert(straight.every((x,i)=>x[1]!==initial[i][1]))
    await toggle.click()
    assert.equal(await toggle.getAttribute('aria-pressed'),'false')
    const restored=await paths()
    assert.equal(digest(JSON.stringify(restored)),digest(JSON.stringify(initial)))
    const group=inner().getByRole('button',{name:/^社群 \d+$/}).first()
    const number=Number((await group.getAttribute('aria-label')).split(' ').at(-1))
    const members=network.tables[table].flatMap((r,i)=>r.community===number?[i]:[])
    assert(members.length>0)
    await group.press('Enter')
    await inner().locator('.sl-selected'+selected(table,members[0])).waitFor({state:'attached'})
    const got=await inner().locator('.sl-selected[data-mark]').evaluateAll(ns=>ns.map(n=>n.dataset.mark))
    assert.deepEqual(got.sort(),members.map(v=>table+':'+v).sort())
    await p.locator('.compareLatest').click()
    const both=[inner('.linkedPlot',0),inner('.linkedPlot',1)]
    for(const plot of both) await plot.locator(selected(table,0)).waitFor({state:'attached',timeout:60000})
    await p.locator('.metric-highlights').waitFor()
    await capture(p,dir,'pair',2)
    await both[0].locator(selected(table,0)).press('Enter')
    await both[1].locator('.sl-selected'+selected(table,0)).waitFor({state:'attached'})
    await linked.locator('tr[aria-selected=true][data-index="0"]').waitFor()
    const sizes=()=>p.locator('.linkedPlot').evaluateAll(nodes=>nodes.map(n=>n.getBoundingClientRect().width))
    const originalSizes=await sizes()
    const previousDraws=await p.locator('.linkedSurface').evaluateAll(plots=>plots.map(n=>Number(n.dataset.draw)))
    await p.getByLabel('左图宽度').fill('42')
    await p.waitForFunction(previous=>[...document.querySelectorAll('.linkedSurface')].every(
      (n,i)=>Number(n.dataset.draw)>previous[i]),previousDraws)
    const [leftWidth,rightWidth]=await sizes()
    assert(leftWidth<originalSizes[0] && rightWidth>originalSizes[1])
    assert(Math.abs(leftWidth/(leftWidth+rightWidth)-0.42)<0.005)
    for(const pane of both)
      await pane.locator('.sl-selected'+selected(table,0)).waitFor({state:'attached'})
    await capture(p,dir,'resized',2)
    const verifiedFiles=[...fetched]
    await p.locator('.sessionLanguage').click()
    await button(p,'Metrics').click()
    for(const view of next.checks.views) {
      await p.getByLabel('Measured viewport').selectOption({label:view.width+' × '+view.height})
      const prior=network.checks.views.find(d=>d.width===view.width)
      const cells=p.getByRole('row',{name:/Node–edge occlusions/}).locator('td')
      assert.deepEqual((await cells.allTextContents()).slice(0,2),
        [prior.network.node_edge_occlusion,view.network.node_edge_occlusion].map(String))
    }
    // A new fetch would try to attach the same sealed program twice, then time out.
    for(const plot of both)
      await plot.locator('.sl-selected'+selected(table,0)).waitFor({state:'attached'})
    assert.deepEqual(fetched,verifiedFiles,'Switching language must keep the original two frames')
    assert.equal(await p.title(),'ScholarLens · Compare layouts')
    assert.equal(await p.getByLabel('Left chart width').inputValue(),'42')
    await button(p,'Reset both').click()
    await p.waitForFunction(()=>[...document.querySelectorAll('.linkedSurface')].every(
      n=>Number(n.dataset.draw)>0))
    assert.equal(await p.getByLabel('Left chart width').inputValue(),'50')
    assert.deepEqual(await sizes(),originalSizes)
    assert.equal(await linked.locator('tr[aria-selected=true]').count(),0)
    await p.locator('.linkedHeading a[href="#v5-3"]').click()
    await ready(next)
    await p.setViewportSize({width:390,height:844})
    await p.locator('.sessionLanguage').click()
    await p.waitForFunction(()=>Number(document.querySelector('.linkedSurface')?.dataset.draw)>1)
    await capture(p,dir,'phone',1)
    await p.locator('a[href="#session"]').first().click()
    await p.locator('.currentLink').click()
    await ready(annual)
    if(!live) {
      corrupt='q2.json'
      await p.locator('a[href="#v5-2"]').first().click()
      await p.locator('.verifiedSession [role="alert"]').waitFor()
      assert.equal(await p.locator('.verifiedSession iframe').count(),0)
      corrupt='q3.embed.html'
      await p.locator('a[href="#v5-3"]').first().click()
      await p.locator('.verifiedPlot [role="alert"]').waitFor()
      assert.equal(await p.locator('.verifiedPlot iframe').count(),0)
    }
    assert.deepEqual(outgoing,[])
    assert.deepEqual(errors,[])
  } catch(error) {
    await p.screenshot({path:join(dir,'failed.png')})
    throw error
  }
})
console.log('Verified v5 replay, offline export digest, inspect, selection, matched views, language and phone')
