// Executed by Playwright in the isolated frame. Only serializable geometry
// leaves the frame. getScreenCTM includes transforms, margins and viewBox fit.
export function captureGeometry({network, spacing=2, maxSamples=140000}={}) {
  const chart=document.getElementById('chart')
  const shown=e=>{
    if (!e.checkVisibility({opacityProperty:true,visibilityProperty:true})) return false
    const css=getComputedStyle(e)
    return Number(css.opacity)>0 && css.visibility!=='hidden' && css.display!=='none'
  }
  const box=e=>{
    const r=e.getBoundingClientRect()
    return {left:r.left,right:r.right,top:r.top,bottom:r.bottom,
      width:r.width,height:r.height,x:r.x+r.width/2,y:r.y+r.height/2}
  }
  // The rendered root SVG excludes neighboring HTML panels and legends.
  // Its screen rectangle is independent of fitted/zoomed groups inside it.
  const owners=new Map(), plots=[]
  function plotIndex(el) {
    if(!network)return null
    let owner=el.ownerSVGElement
    if(!owner)return null
    while(owner.ownerSVGElement)owner=owner.ownerSVGElement
    if(!owners.has(owner)){
      const b=box(owner)
      const left=Math.max(0,b.left),right=Math.min(innerWidth,b.right)
      const top=Math.max(0,b.top),bottom=Math.min(innerHeight,b.bottom)
      owners.set(owner,plots.length)
      plots.push({left,top,right,bottom,width:right-left,height:bottom-top})
    }
    return owners.get(owner)
  }
  const labels=[]
  for(const e of chart.querySelectorAll('svg text, [data-label], [data-axis-note]')) {
    const text=e.textContent.trim()
    if(!text || !shown(e)) continue
    const r=box(e)
    if(!r.width || !r.height) continue
    const css=getComputedStyle(e)
    const owner=e.ownerSVGElement
    const clip=owner&&getComputedStyle(owner).overflow!=='visible'?box(owner):null
    const clipped=clip&&(r.left<clip.left-3||r.right>clip.right+3||r.top<clip.top-3||r.bottom>clip.bottom+3)
    const transform=e instanceof SVGGraphicsElement?e.getScreenCTM():null
    const screenFont=parseFloat(css.fontSize)*(transform?Math.hypot(transform.c,transform.d):1)
    labels.push({...r,screenFont,plot:plotIndex(e),clipped:!!clipped,text:text.slice(0,180),tick:!!e.closest('.tick,[data-tick]'),
      axis:e.closest('[data-axis]')?.getAttribute('data-axis')??null,
      color:e instanceof SVGElement?css.fill:css.color,font:parseFloat(css.fontSize)})
  }
  let smooth=false, sampleCount=0, capped=false
  const nodes=[], paths=[], rects=[], targets=[]
  let invalid=0, keyboard=0, visible=0, outside=0, unregistered=0
  const all=[...chart.querySelectorAll('[data-mark]')]
  const byTable={}
  for(const el of all) {
    const [key,id]=el.getAttribute('data-mark').split(':')
    const index=Number(id)
    byTable[key]=(byTable[key]||0)+1
    if(chart.__slBound && !chart.__slBound(el,key,index)) unregistered++
    if(/NaN|undefined|Infinity/.test(el.getAttribute('d')||'')) invalid++
    const r=box(el)
    if(!shown(el)||!(r.width||r.height)) continue
    if(r.right<0||r.bottom<0||r.left>innerWidth||r.top>innerHeight) continue
    visible++
    if(r.left < -2||r.top < -2||r.right>innerWidth+2||r.bottom>innerHeight+2) outside++
    if(el.tabIndex>=0 && el.getAttribute('aria-label')?.trim()) keyboard++
    if(document.elementFromPoint(r.x,r.y)?.closest('[data-mark]')===el){
      const line=['path','line','polyline'].includes(el.localName)
      targets.push([r.x,r.y,key,index,line?0:Math.min(r.width,r.height)])
    }
    if(el.localName==='rect') rects.push({...r,key,index})
    if(!network) continue
    if(key===network.table) {
      const glyph=el.matches('circle,ellipse')?el:el.querySelector('circle,ellipse')||el
      const g=box(glyph)
      nodes.push({index,bounds:g,plot:plotIndex(glyph),x:g.x,y:g.y,r:Math.min(g.width,g.height)/2})
    }
    if(key!==network.edges) continue
    const edge=el.matches('line,polyline,path')?el:el.querySelector('line,polyline,path')
    if(!edge || !shown(edge)) continue
    const css=getComputedStyle(edge)
    if(css.stroke==='none'||Number(css.strokeOpacity)===0||parseFloat(css.strokeWidth)<=0)continue
    const matrix=edge.getScreenCTM()
    if(!matrix) continue
    const length=edge.getTotalLength()
    const scale=Math.max(Math.hypot(matrix.a,matrix.b),Math.hypot(matrix.c,matrix.d))
    const steps=Math.max(1,Math.ceil(length*scale/spacing))
    sampleCount+=steps
    if(!Number.isFinite(steps)||sampleCount>maxSamples) { capped=true;continue }
    const points=[]
    for(let j=0;j<=steps;j++){
      const p=edge.getPointAtLength(length*j/steps).matrixTransform(matrix)
      points.push([p.x,p.y])
    }
    const stroke=parseFloat(css.strokeWidth)*(css.vectorEffect==='non-scaling-stroke'?1:scale)
    if(length && stroke>0) paths.push({index,points,stroke})
  }
  for(const path of chart.querySelectorAll('path[d]')){
    const css=getComputedStyle(path)
    if(!shown(path)||css.stroke==='none'||Number(css.strokeOpacity)===0||path.closest('defs,.domain,.tick')) continue
    if(/[cqsStTCQ]/.test(path.getAttribute('d')) && path.getBoundingClientRect().width>10) smooth=true
  }
  const ranges=[...chart.querySelectorAll('[data-interval]')].filter(shown).map(el=>({
    id:el.getAttribute('data-interval'),...box(el),
  }))
  // Internal scrollbars can cut off a category key while the iframe fits.
  let horizontalScroll=0
  for(const e of chart.querySelectorAll('div,section,aside,ul,ol,nav,header,fieldset,figure')){
    if (e.clientWidth>0 && e.scrollWidth>e.clientWidth+3 && shown(e) &&
        ['auto','scroll'].includes(getComputedStyle(e).overflowX))
      horizontalScroll=Math.max(horizontalScroll,e.scrollWidth-e.clientWidth)
  }
  const first=targets[0]
  targets.sort((a,b)=>b[4]-a[4])
  return {
    first,ranges,width:innerWidth,height:innerHeight,marks:all.length,visible,byTable,keyboard,invalid,unregistered,
    labels,rects,targets,outside,smooth,nodes,paths,capped,spacing,plots,horizontalScroll,
    scroll:chart.scrollWidth>chart.clientWidth+2 || chart.scrollHeight>chart.clientHeight+2,
  }
}
