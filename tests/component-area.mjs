// Direct layout readback. No example program is used to generate a new answer.
import { chromium } from 'playwright'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { componentGeometry } from '../engine/verify/metrics/footprint.mjs'
import { captureGeometry } from '../engine/verify/metrics/geometry.mjs'
import { metrics, VIEWPORTS } from '../engine/verify/metrics/index.mjs'
import { inspectViewport, openPreview, repairFeedback } from '../scripts/inspect-frame.mjs'
import { measureMarks } from '../scripts/verify-design.mjs'

const network = {table:'stations',key:'id',edges:'routes',source:'a',target:'b'}
const rows = Array.from({length:12},(_,i)=>({id:40-i, name:'Depot '+i}))
const arc = (i,j)=>({a:rows[i].id,b:rows[j].id})
const links = [...Array.from({length:7},(_,i)=>arc(i+1,i)),arc(9,8)]
const tables = {stations:rows,routes:links}
const mark = {table:'stations',tag:'circle',labelField:'name'}
const design = {marks:[mark,{table:'routes',tag:'line'}]}
const input = {tables,network,design}
const plot = {left:100,top:10,right:300,bottom:110,width:200,height:100}
const nodes = rows.map((_,index)=>{
  const left = index>=8?280:100+12*index, top=index>=8?100:10+6*index
  return {index,plot:0,bounds:{left,top,right:left+16,bottom:top+18}}
}).reverse()
const scene = {width:350,height:120,plots:[plot],nodes,labels:[]}
const metric = (delta={},edges=links,contract=mark)=>
  componentGeometry({...scene,...delta},rows,edges,network,contract)
const base = metric()
assert.equal(base.share,.30)
assert.equal(base.threshold,.30)
assert.equal(base.components,4)
assert.equal(base.edges,7)
assert.equal(base.nodes,8)
assert.equal(base.isolates,2)
assert.equal(base.direct_names,0)
assert.equal(metric({},links,{}).direct_names,null)
assert.equal(metric({},links,{channels:{x:'id'}}).threshold,null)
assert.equal(metric({},links.slice(0,4)).threshold,null)
assert.equal(metric({},[...links,...Array(9).fill(arc(9,10))]).threshold,null)
assert.equal(metric({},[arc(1,2),arc(5,4)]),null)
assert.equal(metric({},[...links,{a:0,b:1}]),null)
assert.equal(metric({raster:true}),null)
assert.equal(metric({nodes:nodes.slice(1)}),null)
assert.equal(metric({nodes:nodes.map(n=>n.index===3?{...n,plot:1}:n)}),null)
assert.equal(metric({nodes:nodes.map(n=>n.index===3?{...n,index:5}:n)}),null)
const label = {left:120,top:20,right:173,bottom:34,font:12,plot:0,text:'Depot 0'}
assert.equal(metric({labels:[label,label,{...label,text:'Depot 1',clipped:true},
  {...label,text:'Depot 2',font:9},{...label,text:'Depot 3',tick:true},
  {...label,text:'Depot 4',plot:1},{...label,text:'Depot 5',left:-2}]}).direct_names,1)

const browser = await chromium.launch({channel:process.env.SL_BROWSER||'chrome',chromiumSandbox:true,
  args:['--disable-background-networking']})
try {
  // The old live run is read back as-is. Its contract predates direct labels.
  const old = f=>readFileSync('docs/agent-runs/v3-20261218/q2.'+f,'utf8')
  const archived = JSON.parse(old('json'))
  const html = old('embed.html').match(/srcdoc="([^"]*)"><\/iframe>/)[1]
    .replaceAll('&quot;','"').replaceAll('&#x27;',"'").replaceAll('&gt;','>')
    .replaceAll('&lt;','<').replaceAll('&amp;','&')
  assert.ok(html.includes(archived.code))
  const page = await openPreview(browser,VIEWPORTS[0])
  for (const viewport of VIEWPORTS) {
    const {view} = await inspectViewport(browser,{...archived,html},viewport,{auditOnly:true})
    const c = view.network.component
    assert.equal(c.nodes,32)
    assert.equal(c.edges,73)
    assert.equal(c.direct_names,null)
    assert.ok(c.share > 0 && c.share < .12)
    const warning=repairFeedback(view,archived).find(s=>s.includes('30%'))
    const dimensions=([l,t,r,b])=>[Math.round(r-l),Math.round(b-t)].join('×')
    assert.ok(warning.includes(dimensions(c.bounds)+' / SVG '+dimensions(c.plot)))
    assert.ok(!repairFeedback(view,{}).some(s=>s.includes('30%')))
    if(viewport.width===900)assert.ok(view.layout.horizontal_scroll_px>0)
    await page.setViewportSize(viewport)
    for (const factor of [1, .35]) {
      // A small plot offset from the origin, separate from its key and sidebar.
      const points = rows.map((r,i)=>i<8?[15+70*(i%4),20+96*Math.floor(i/4)]:[20+62*(i-8),151])
      const paths = links.map(({a,b},i)=>{
        const [x,y]=points[40-a], [u,v]=points[40-b]
        return '<line data-mark="routes:'+i+'" x1="'+x+'" x2="'+u+'" y1="'+y+'" y2="'+v+'" stroke="#274363"/>'
      }).join('')
      const dots = points.map(([x,y],i)=>
        '<circle data-mark="stations:'+i+'" cx="'+x+'" cy="'+y+'" r="5"/>').join('')
      const names = '<text x="26" y="24">Depot 0</text><text x="166" y="113">Depot 6</text>'
      const body = '<div id="chart"><div style="width:230px;overflow:auto"><div style="width:'+
        (factor===1?200:360)+'px;height:25px">Routes</div></div>'+
        '<svg style="margin-left:42px" width="290" height="175"><g transform="scale('+factor+')">'+
        paths+dots+'</g>'+(factor===1?names:'')+'</svg></div>'
      await page.evaluate(html=>{document.body.innerHTML=html},body)
      const geometry = await page.evaluate(captureGeometry,{network})
      const marks = await page.evaluate(measureMarks,design.marks)
      const actual = metrics(geometry,marks,input)
      const feedback = repairFeedback(actual,input)
      const box = actual.network.component
      assert.equal(box.direct_names,factor===1?2:0)
      assert.ok(Math.abs(box.share-220*106*factor**2/(290*175))<1e-5)
      for(const key of ['small_component','missing_direct_names','horizontal_scroll'])
        assert.equal(actual.issues.includes(key),factor<1,key)
      assert.equal(feedback.length,factor===1?0:3,feedback.join(' / '))
      const constrained = metrics(geometry,marks,{...input,design:{...design,marks:[
        {...mark,channels:{x:'id'}},design.marks[1]]}})
      assert.ok(!constrained.issues.includes('small_component'))
    }
  }
  await page.close()
} finally {await browser.close()}
console.log('Component footprint, direct labels and wrapped keys checked on fixtures and the unmodified v3 replay.')
