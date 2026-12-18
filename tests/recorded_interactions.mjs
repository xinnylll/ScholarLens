// Inspect the immutable v5 offline programs through their real controls.
// This test knows the released controls. No part is imported by the application.
import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { chromium } from 'playwright'

const edition='v5-20261219'
const base='docs/verified/'+edition+'/'
const manifest=JSON.parse(readFileSync(base+'manifest.json'))
const report='docs/results/v5-interactions.json'
function verified(name) {
  const bytes=readFileSync(base+name)
  assert.equal(createHash('sha256').update(bytes).digest('hex'),manifest.files[name])
  return name.endsWith('.json') ? JSON.parse(bytes) : pathToFileURL(resolve(base+name)).href
}
const prior=verified('q2.json'), revised=verified('q3.json')
assert.equal(prior.id,revised.parent)
assert.deepEqual(prior.tables,revised.tables)
const spec=prior.operators.find(x=>x.op==='graph.louvain')
const nodes=prior.tables[spec.table], edges=prior.tables[spec.edges]
const groups=new Map(nodes.map(n=>[n[spec.key],n.community]))
const sides=edges.map(e=>[groups.get(e[spec.source]),groups.get(e[spec.target])])
const connected=[...new Set(sides.flat())].sort((a,b)=>a-b)
const threshold=0.5
const byRow=(table,i)=>'[data-mark="'+table+':'+i+'"]'
const links='[data-mark^="'+spec.edges+':"]'
const browser=await chromium.launch({channel:process.env.SL_BROWSER || 'chrome'})
const viewport={width:1100,height:700}

async function reopen(n){
  const p=await browser.newPage({offline:true,viewport})
  p.setDefaultTimeout(7000)
  p.on('pageerror',e=>{throw e})
  await p.goto(verified('q'+n+'.html'))
  await p.mouse.move(1,1)
  const f=p.frames()[1]
  await f.locator('[data-mark]').first().waitFor({state:'attached'})
  await f.evaluate(()=>document.fonts.ready)
  // Wait through the recorded frame's 120 ms resize debounce on cold launch.
  await f.waitForFunction(expected=>document.querySelectorAll('[data-mark]').length===expected,
                          n===1?verified('q1.json').checks.marks:nodes.length+edges.length)
  await p.waitForTimeout(280)
  return f
}

async function emphasized(f) {
  const active=await f.locator(links).evaluateAll((matches,minimum)=>matches.filter(el=>{
    let opacity=Number(getComputedStyle(el).strokeOpacity)
    for(let current=el;current;current=current.parentElement) {
      const css=getComputedStyle(current)
      if(css.display==='none'||css.visibility!=='visible')return false
      opacity*=Number(css.opacity)
    }
    return opacity>=minimum
  }).map(el=>Number(el.dataset.mark.split(':')[1])).sort((a,b)=>a-b),threshold)
  assert.equal(new Set(active).size,active.length)
  return active
}

async function checkAnnual() {
  const f=await reopen(1)
  const doc=verified('q1.json')
  const table=doc.operators.find(o=>o.op==='proportion.wilson').table
  const pct=n=>(100*n).toFixed(1)+'%'
  for (const [i,r] of doc.tables[table].entries()){
    await f.locator(byRow(table,i)).focus()
    const text=await f.locator('body').innerText()
    for (const s of [r.year+' 年｜'+pct(r.rate),'区间 '+pct(r.low95)+' 至 '+pct(r.high95),
                     '总数 '+r.total_papers,'可判定 '+r.total,'跨机构 '+r.success,'未知 '+r.unknown_count]) {
      assert(text.includes(s),'Unmatched annual detail '+s)
    }
  }
  return doc.tables[table].length
}

try {
  const annual=await checkAnnual()
  const a=await reopen(2), b=await reopen(3)
  const options=a.getByRole('combobox',{name:'高亮社群'})
  const arcs=b.getByRole('button',{name:/^社群 \d+$/})
  const labels=await arcs.evaluateAll(el=>el.map(e=>Number(e.getAttribute('aria-label').split(' ')[1])))
  assert.deepEqual(labels.sort((x,y)=>x-y),connected)
  const rows=[]
  for(const g of connected){
    const incident=sides.flatMap((ab,i)=>ab.includes(g)?[i]:[])
    const crossing=incident.filter(i=>sides[i][0]!==sides[i][1])
    await options.selectOption(String(g))
    const target=b.getByRole('button',{name:'社群 '+g,exact:true})
    await target.press('Enter')
    const before=await emphasized(a), after=await emphasized(b)
    assert.deepEqual(before,incident)
    assert.deepEqual(after,crossing)
    const memberIndexes=nodes.flatMap((r,i)=>r.community===g?[i]:[])
    const selected=await b.locator('.sl-selected[data-mark]').evaluateAll(list=>list.map(e=>e.dataset.mark).sort())
    assert.deepEqual(selected,memberIndexes.map(i=>spec.table+':'+i).sort())
    const others=new Set(crossing.flatMap(i=>sides[i]).filter(group=>group!==g))
    const panel=await b.locator('body').innerText()
    assert(panel.includes('社群 '+g+' · '+memberIndexes.length+' 位作者'))
    assert(panel.includes(crossing.length+' 条跨社群合著关系 · '+others.size+' 个对端社群'))
    rows.push({group:g,members:memberIndexes.length,other_groups:others.size,
               cross_group_edges:crossing.length,emphasized_before:before,emphasized_after:after})
  }
  for (const [i,edge] of edges.entries()) {
    await b.locator(byRow(spec.edges,i)).focus()
    const text=await b.locator('body').innerText()
    assert(text.includes('论文 ID：'+edge.paper_ids),'Missing contributing works for '+i)
    assert(text.includes('共享论文 '+edge[spec.weight]+' 篇'))
    assert.deepEqual(await emphasized(b),[i])
  }
  const all=rows.flatMap(row=>row.emphasized_after)
  const result={edition,viewport,threshold,annual_details:annual,edge_details:edges.length,
      distinct_cross_group_edges:new Set(all).size,groups:rows,
      emphasis_events:{before:rows.reduce((n,r)=>n+r.emphasized_before.length,0),after:all.length}}
  if(process.argv.includes('--write')) writeFileSync(report,JSON.stringify(result,null,2)+'\n',{flag:'wx'})
  assert.deepEqual(result,JSON.parse(readFileSync(report)))
  console.log('Verified annual details, selectors and edge IDs',annual,rows.length,edges.length)
  console.log('High-opacity line incidences across connected group selections',result.emphasis_events)
} finally { await browser.close() }
