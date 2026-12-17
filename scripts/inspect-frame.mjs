import { performance } from 'node:perf_hooks'
import { measureMarks, verifyDesign } from './verify-design.mjs'
import { captureGeometry } from '../engine/verify/metrics/geometry.mjs'
import { metrics, VIEWPORTS } from '../engine/verify/metrics/index.mjs'

const ORIGIN='http://127.0.0.1/preview'
const critical=new Set(['coverage','encoding','unregistered_mark','discrete_smoothing',
  'zero_baseline','truncated_axis','missing_interval','interaction'])

export async function openPreview(browser,viewport) {
  const page=await browser.newPage({offline:true,viewport})
  await page.route('**/*',r=>r.request().url()===ORIGIN?r.fulfill({
    contentType:'text/html',body:'<style>*{margin:0;border:0}iframe{display:block;width:100vw;height:100vh}</style>'+
      '<iframe sandbox="allow-scripts"></iframe>',
  }):r.abort())
  await page.goto(ORIGIN)
  return page
}

export async function loadPreview(page,html) {
  await page.evaluate(html=>{
    const f=document.querySelector('iframe')
    window.events=[]
    window.onmessage=e=>{
      if(e.source!==f.contentWindow||e.data?.token!=='')return
      if(['ready','selection','error'].includes(e.data.kind)) window.events.push(e.data)
    }
    f.srcdoc=html
  },html)
  await page.waitForFunction(()=>events.some(e=>e.kind==='ready'||e.kind==='error'),
    null,{timeout:4000})
  const event=await page.evaluate(()=>events.find(e=>e.kind==='ready'||e.kind==='error'))
  if(event.kind==='error')throw Error(String(event.payload).slice(0,220))
  const frame=page.frames()[1]
  await frame.evaluate(async()=>{
    await document.fonts.ready
    await new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve())))
  })
  return {frame,audit:event.payload}
}

async function interaction(page,frame,targets) {
  const hit=targets[0]
  if(!hit) return {select:false,tooltip:false,keyboard_select:false}
  const [x,y,key,index]=hit
  await page.mouse.move(1,1)
  await page.mouse.move(x,y,{steps:3})
  const tooltip=await frame.locator('#tip').waitFor({state:'visible',timeout:600}).then(()=>true,()=>false)
  await page.mouse.click(x,y)
  const select=await page.waitForFunction(([k,i])=>events.some(e=>
    e.kind==='selection' && e.payload?.[k]?.includes(i)),[key,index],{timeout:650}).then(()=>true,()=>false)
  const focused=await frame.evaluate(([key,i])=>{
    const el=[...document.querySelectorAll('[data-mark]')].find(el=>el.dataset.mark===key+':'+i)
    if(!el)return document.activeElement?.getAttribute('role')==='group'
    el.focus()
    return document.activeElement===el
  },[key,index])
  let keyboard_select=false
  if(focused && select){
    await page.keyboard.press('Enter')
    keyboard_select=await page.waitForFunction(([k,i])=>{
      const selections=events.filter(e=>e.kind==='selection')
      return selections.length>=2 && !selections.at(-1).payload?.[k]?.includes(i)
    },[key,index],{timeout:500}).then(()=>true,()=>false)
  }
  return {select,tooltip,keyboard_select,hit:{table:key,index}}
}

export async function inspectViewport(browser,input,viewport,{auditOnly=false}={}) {
  const {html,design,network}=input
  const page=await openPreview(browser,viewport)
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message.slice(0,170)))
  try {
    const start=performance.now()
    const {frame,audit}=await loadPreview(page,html)
    const render_ms=Math.round((performance.now()-start)*100)/100
    if(errors.length)throw Error(errors.join(', '))
    const scene=await frame.evaluate(captureGeometry,{network})
    const observed=design?await frame.evaluate(measureMarks,design.marks):[]
    if(design?.marks.some(m=>m.tag==='canvas')) {
      const layers=JSON.parse(await frame.evaluate(()=>JSON.stringify(
        document.getElementById('chart').__slSurfaces?.()||[])))
      for(const layer of layers) {
        scene.targets.push(...layer.targets)
        scene.marks+=layer.marks.length
        for(const mark of layer.marks) {
          observed.push(mark)
          scene.byTable[mark.table]=(scene.byTable[mark.table]||0)+1
          if(mark.visible){scene.visible++;if(layer.keyboard)scene.keyboard++}
        }
      }
      scene.raster=true
    }
    const view=metrics(scene,observed,input)
    if(scene.raster)view.readback='Host surface registrations and sampled hits. No per-pixel channel verification.'
    const test=await interaction(page,frame,scene.targets)
    Object.assign(view,test,{render_ms})
    if(!test.select||!test.tooltip||!test.keyboard_select)view.issues.push('interaction')
    if(network && scene.first?.[2]===network.edges && scene.first!==scene.targets[0]) {
      // Preserve a separate probe of the first dense edge, even when a larger
      // entity is the reliable representative target for general interaction.
      await page.evaluate(()=>{window.events=[]})
      view.edge_probe=await interaction(page,frame,[scene.first])
      if(!view.edge_probe.select||!view.edge_probe.tooltip)view.issues.push('edge_hit_miss')
    }
    let verified
    if(design && !auditOnly) {
      try { verified=verifyDesign(input,audit,observed) }
      catch(e) {view.issues.push('contract');view.reason=e.message.slice(0,220)}
    }
    if(scene.invalid || !scene.visible) view.issues.push('invalid_geometry')
    if(errors.length)throw Error(errors.join(', '))
    return {view,verified,byTable:scene.byTable,invalid:scene.invalid}
  } finally {await page.close()}
}

// Only a checked contract can trigger layout repair. Legacy readbacks remain
// available, and advisory diagnostics never silently turn into failed runs.
export function repairFeedback(view, input) {
  const problems=view.issues.filter(k=>critical.has(k)||k==='invalid_geometry')
  if(view.layout.clipped>Math.max(5,view.layout.labels*.25))problems.push('clipped labels')
  if (input.design && input.network) {
    const c=view.network?.component
    if(view.issues.includes('small_component')) {
      const size=([l,t,r,b])=>Math.round(r-l)+'×'+Math.round(b-t)
      problems.push('main component '+size(c.bounds)+' / SVG '+size(c.plot)+' ('+(c.share*100).toFixed(1)+
        '%, need ≥'+Math.round(c.threshold*100)+'%). Fit both dimensions after controls')
    }
    if(view.issues.includes('missing_direct_names'))
      problems.push('place at least two full entity labels on the plot')
    if(view.issues.includes('horizontal_scroll'))
      problems.push('wrap the key or controls, horizontal overflow '+view.layout.horizontal_scroll_px+'px')
  }
  return problems
}

export async function inspect(browser,input,options={}) {
  const results=[]
  for(const v of VIEWPORTS)results.push(await inspectViewport(browser,input,v,options))
  const views=results.map(r=>r.view)
  const primary=views[0]
  // Preserve the original fields for archived contracts and the existing UI.
  const stats={marks:primary.marks,byTable:results[0].byTable,visible:primary.visible,
    invalid:results[0].invalid,clipped:primary.layout.clipped,labels:primary.layout.labels,
    tooltip:primary.tooltip,select:primary.select,design:results[0].verified,views,metric_version:1}
  if(!options.auditOnly) {
    const flags=[]
    for(const v of views) {
      if(!input.design && v!==primary)continue
      if(v.reason && !flags.includes(v.reason)) flags.push(v.reason)
      const failures=repairFeedback(v,input)
      if(failures.length)flags.push(v.width+'×'+v.height+' '+failures.join(', '))
    }
    if(flags.length)stats.error=flags.join(' · ').slice(0,350)
  }
  return stats
}
