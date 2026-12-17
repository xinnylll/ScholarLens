import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { writeFileSync } from 'node:fs'
import { VIEWPORTS, metrics } from '../engine/verify/metrics/index.mjs'
import { captureGeometry } from '../engine/verify/metrics/geometry.mjs'
import { measureMarks } from '../scripts/verify-design.mjs'
import { cases } from './faults.mjs'
import { openPreview } from '../scripts/inspect-frame.mjs'
import { spearman } from '../engine/verify/metrics/channels.mjs'

assert.equal(cases.length,20)
assert.equal(spearman([1,1,3],[2,2,7]),1)
assert.equal(spearman([1,2,3],[3,2,1]),-1)
assert.equal(spearman([1,2],[3,3]),null)
const browser=await chromium.launch({channel:process.env.SL_BROWSER||'chrome',chromiumSandbox:true,
  args:['--disable-background-networking']})
const results=cases.map(({id,expected})=>({id,expected,byWidth:{}}))
try {
  const page=await openPreview(browser,VIEWPORTS[0])
  for(const viewport of VIEWPORTS){
    await page.setViewportSize(viewport)
    for(const [index,{render}] of cases.entries()){
      const key=viewport.width
      const pair=results[index].byWidth[key]={}
      for(const bad of [false,true]){
        const {svg,input}=render(bad)
        // Trusted static fixtures, in an offline document with no script.
        await page.evaluate(svg=>{
          document.body.innerHTML='<div id="chart" style="height:100vh;overflow:auto">'+svg+'</div>'
        },svg)
        const scene=await page.evaluate(captureGeometry,{network:input.network})
        const observed=await page.evaluate(measureMarks,input.design.marks)
        const measured=metrics(scene,observed,input)
        pair[bad?'fault':'clean']=measured.issues
      }
    }
  }
  const misses=results.filter(r=>!Object.values(r.byWidth).every(p=>p.fault.includes(r.expected)))
  const falseAlarms=results.filter(r=>Object.values(r.byWidth).some(p=>p.clean.length))
  const tpr=(results.length-misses.length)/results.length,fpr=falseAlarms.length/results.length
  const report={tpr,fpr,browser:browser.version(),n:results.length,results}
  writeFileSync('.local/metric-fixtures.json',JSON.stringify(report,null,2)+'\n')
  console.log('20 paired DOM fixtures × 3 viewports, TPR',tpr,'FPR',fpr,
    'misses',misses.map(x=>x.id),'false positives',falseAlarms.map(x=>[x.id,x.byWidth[900].clean]))
  assert(tpr>=0.90 && fpr<=0.05)
} finally { await browser.close() }
