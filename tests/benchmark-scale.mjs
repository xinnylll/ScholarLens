// Scripted camera interaction in an offline sandbox. Measure completed Sigma
// camera updates on distinct animation frames and elapsed time. These are local observations, not a target.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { platform, arch } from 'node:os'
import { performance } from 'node:perf_hooks'
import { chromium } from 'playwright'
import { hierarchy,pack,group } from 'd3'
import { openPreview, loadPreview } from '../scripts/inspect-frame.mjs'

const dir='.local/scale/'
const software = process.argv.includes('--software')
const flags = ['--disable-background-networking']
if (software) flags.push('--use-angle=swiftshader')
const browser=await chromium.launch({channel:process.env.SL_BROWSER||'chrome',chromiumSandbox:true,
  args:flags})
const environment={platform:platform(),arch:arch(),browser:browser.version(),headless:true,
  viewport:{width:1200,height:800}}
const report={environment,mode:'scripted mock · full data',runs:[]}
const sorted=values=>values.slice().sort((a,b)=>a-b)
const quantile=(values,q)=>sorted(values)[Math.ceil(values.length*q)-1]
const round=n=>Math.round(n*100)/100

try {
  for(const name of ['shared_works','internal_references']) {
    const page=await openPreview(browser,environment.viewport)
    const html=readFileSync(dir+name+'.frame','utf8')
    const doc=JSON.parse(readFileSync(dir+name+'.json','utf8'))
    const start=performance.now()
    const {frame}=await loadPreview(page,html)
    const firstFrame=round(performance.now()-start)
    const surface=frame.locator('[data-zoom]')
    await surface.waitFor({state:'visible'})
    const backend=await frame.evaluate(()=>{
      for(const canvas of document.querySelectorAll('canvas')){
        const gl=canvas.getContext('webgl2')||canvas.getContext('webgl')
        if(!gl)continue
        const info=gl.getExtension('WEBGL_debug_renderer_info')
        return {gl:gl.getParameter(gl.VERSION),renderer:gl.getParameter(info?info.UNMASKED_RENDERER_WEBGL:gl.RENDERER)}
      }
    })
    assert(backend?.gl,'No active WebGL canvas')
    if (software) assert.match(backend.renderer, /swiftshader/i, 'Unexpected WebGL backend')
    // Capture the composited screen instead of trusting registration metadata.
    const shot=await page.screenshot({path:dir+name+(software?'.software.png':'.png')})
    const visiblePixels=await page.evaluate(async encoded=>{
      const img=new Image()
      img.src='data:image/png;base64,'+encoded
      await img.decode()
      const canvas=document.createElement('canvas')
      canvas.width=img.width;canvas.height=img.height
      const ctx=canvas.getContext('2d')
      ctx.drawImage(img,0,0)
      const rgba=ctx.getImageData(0,55,img.width,img.height-55).data
      let count=0
      for(let i=0;i<rgba.length;i+=4)if(rgba[i]<235||rgba[i+1]<235||rgba[i+2]<235)count++
      return count
    },shot.toString('base64'))
    assert(visiblePixels>1000,'Empty drawing surface')
    // Sample the displayed camera at most once per animation frame. Empty
    // callbacks and repeated renders with the same camera do not count.
    await surface.evaluate(el=>{
      window.times=[];window.acquiring=true
      let last=el.dataset.camera
      function sample(t){
        if(!window.acquiring)return
        const current=el.dataset.camera
        if(current!==last){
          times.push({t,zoom:Number(el.dataset.zoom)})
          last=current
        }
        requestAnimationFrame(sample)
      }
      requestAnimationFrame(sample)
    })
    await page.mouse.move(610,410)
    await page.mouse.wheel(0,-250)
    await page.waitForTimeout(290)
    await page.mouse.down()
    await page.mouse.move(730,470,{steps:22})
    await page.mouse.move(590,390,{steps:22})
    await page.mouse.up()
    await page.mouse.wheel(0,250)
    await page.waitForTimeout(380)
    const times=await frame.evaluate(()=>{window.acquiring=false;return times})
    const elapsed=times.at(-1)?.t-times[0]?.t
    assert(times.length>=5 && elapsed>0 && Math.max(...times.map(v=>v.zoom))>1.01,
      'Camera movement did not render')
    const deltas=times.slice(1).map((v,i)=>v.t-times[i].t)
    const fps=round(1000*deltas.length/elapsed)
    // Rebuild the spatial reference from the saved row order outside the
    // figure and click an actual projected node after a further camera change.
    await page.mouse.wheel(0,-280)
    // Outside the timing window. At 3 FPS a fixed 400 ms delay can capture
    // a camera that is still moving. Do not click until zoom has settled.
    await surface.evaluate(async el => {
      let previous = el.dataset.camera, stable = 0
      for (let i = 0; i < 90 && stable < 5; i++) {
        await new Promise(resolve => requestAnimationFrame(resolve))
        const current = el.dataset.camera
        stable = current === previous && Number(el.dataset.zoom) > 1.01 ? stable + 1 : 0
        previous = current
      }
      if (stable < 5) throw Error('Camera did not settle after zoom')
    })
    const [ox,oy,zoom,unit]=(await surface.getAttribute('data-camera')).split(',').map(Number)
    const bbox=await surface.boundingBox()
    const entries=doc.tables.entities.map((d,i)=>({group:d.community??d.year,i}))
    const grouped=Array.from(group(entries,d=>d.group),([key,items])=>({key,items}))
      .sort((a,b)=>b.items.length-a.items.length||a.key-b.key)
    const tree=hierarchy({children:grouped},d=>d.children??d.items).sum(d=>d.i!==undefined?1:0)
      .sort((a,b)=>b.value-a.value)
    pack().size([1000,1000]).padding(2)(tree)
    const point=tree.leaves().map(l=>({i:l.data.i,x:ox+l.x/1000*zoom*unit,
      y:oy-(1-l.y/1000)*zoom*unit})).find(p=>p.x>120&&p.y>120&&p.x<bbox.width-120&&p.y<bbox.height-120)
    assert(point&&zoom>1.01)
    await page.mouse.move(point.x+bbox.x,point.y+bbox.y)
    await page.mouse.click(point.x+bbox.x,point.y+bbox.y)
    await page.waitForFunction(i=>events.at(-1)?.payload?.entities?.[0]===i,point.i,{timeout:5000})
    const button=frame.getByRole('button',{name:'Group totals'})
    await button.click()
    const groups=frame.locator('button').filter({hasText:/internal.*incident/})
    const groupCount=await groups.count()
    assert(groupCount>1)
    await groups.first().click()
    const groupField=doc.network.directed?'year':'community'
    const expected=Object.values(Object.groupBy(doc.tables.entities,r=>r[groupField]))
      .sort((a,b)=>b.length-a.length||a[0][groupField]-b[0][groupField])[0].map(d=>d.id)
    await page.waitForFunction(count=>events.at(-1)?.payload?.entities?.length===count,expected.length)
    const ids=await page.evaluate(()=>events.at(-1).payload.entities)
    assert.deepEqual(ids.map(i=>doc.tables.entities[i].id),expected)
    await frame.getByRole('button',{name:'All links'}).click()
    const entry={name,fingerprint:doc.fingerprint,backend,visiblePixels,
      selectedAfterZoom:{index:point.i,zoom:round(zoom)},
      nodes:doc.tables.entities.length,edges:doc.tables.relations.length,groups:groupCount,
      preflight:doc.checks.views.map(v=>({width:v.width,height:v.height,marks:v.marks,
        firstFrameMs:v.render_ms,bindings:v.bindings,hit:v.hit,select:v.select,keyboard:v.keyboard_select})),
      firstFrameMs:firstFrame,changedFrames:times.length,elapsedMs:round(elapsed),fps,
      p50FrameMs:round(quantile(deltas,.5)),p95FrameMs:round(quantile(deltas,.95)),
      deltasMs:deltas.map(round),maxZoom:round(Math.max(...times.map(v=>v.zoom)))}
    // Those three preflights were generated by the default browser before
    // this benchmark. They are not timings for the optional software backend.
    if (software) delete entry.preflight
    report.runs.push(entry)
    console.log(name,entry.nodes,'nodes',entry.edges,'edges',firstFrame,'ms',fps,'FPS',backend.renderer)
    await page.close()
  }
  writeFileSync(dir+(software?'software.json':'benchmark.json'),JSON.stringify(report,null,2)+'\n')
} finally {await browser.close()}
