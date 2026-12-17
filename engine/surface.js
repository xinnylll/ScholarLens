// Included by frame.py inside the host closure. The renderer supplies geometry
// in local CSS pixels and uses the same mark(target, table, index, label) API.
// Keep one grid per drawable, with no invisible DOM clone per row.
const surfaceTargets=new WeakMap(), surfaces=new Set()
function surface(element) {
  if (!(element instanceof HTMLElement) || !chart.contains(element))
    throw Error('A surface must belong to the chart')
  const tile=16, records=[], bins=new Map(), lookup=new Map()
  const controller=new AbortController(), options={capture:true,signal:controller.signal}
  const overlay=document.createElement('canvas')
  overlay.style.cssText='position:fixed;pointer-events:none;z-index:9997'
  overlay.setAttribute('aria-hidden','true')
  chart.appendChild(overlay)
  const ctx=overlay.getContext('2d')
  let matrix=[1,0,0,1,0,0], scale=1, size=1, focus=-1, cellEntries=0, maxRadius=0
  element.tabIndex=0
  element.setAttribute('role','group')
  element.setAttribute('aria-label','Interactive plot. Arrow keys browse items. Enter selects.')
  function point(x,y,r,style={}) { return target(x,y,x,y,r,false,style) }
  function segment(x,y,u,v,width,style={}) { return target(x,y,u,v,width/2,true,style) }
  function target(x,y,u,v,r,line,style) {
    if(![x,y,u,v,r].every(Number.isFinite) || r<=0 || r>200 ||
       Math.max(Math.abs(x),Math.abs(y),Math.abs(u),Math.abs(v))>50000)
      throw Error('Invalid surface bounds')
    const handle=Object.freeze({})
    surfaceTargets.set(handle,{bind,shape:{x,y,u,v,r,line,style}})
    return handle
  }
  function bind(shape,table,index,label) {
    if(records.length>=100000)throw Error('Too many surface marks')
    const id=table+':'+index
    const rec={...shape,table,index,label,order:records.length}
    records.push(rec)
    if(!lookup.has(id))lookup.set(id,[])
    lookup.get(id).push(rec)
    maxRadius=Math.max(maxRadius,rec.r)
    // Index along the segment rather than filling its entire bounding box.
    const steps=Math.max(1,Math.ceil(Math.hypot(rec.u-rec.x,rec.v-rec.y)/tile))
    let last
    for(let j=0;j<=steps;j++) {
      const x=rec.x+(rec.u-rec.x)*j/steps,y=rec.y+(rec.v-rec.y)*j/steps
      const cell=Math.floor(x/tile)+','+Math.floor(y/tile)
      if(cell===last)continue
      if(++cellEntries>2500000)throw Error('Surface index exceeds the geometry budget')
      if(!bins.has(cell))bins.set(cell,[])
      bins.get(cell).push(rec)
      last=cell
    }
  }
  function screen(x,y) {
    const [a,b,c,d,e,f]=matrix
    return [a*x+c*y+e,b*x+d*y+f]
  }
  function hit(px,py) {
    const [a,b,c,d,e,f]=matrix,det=a*d-b*c
    const x=((px-e)*d-(py-f)*c)/det,y=((py-f)*a-(px-e)*b)/det
    const col=Math.floor(x/tile),row=Math.floor(y/tile)
    const delta=Math.min(128,1+Math.ceil(Math.max(5,maxRadius*size)/scale/tile))
    let winner=null,best=Infinity
    for(let i=col-delta;i<=col+delta;i++) for(let j=row-delta;j<=row+delta;j++) {
      for(const s of bins.get(i+','+j)||[]) {
        const dx=s.u-s.x,dy=s.v-s.y
        const t=Math.max(0,Math.min(1,((x-s.x)*dx+(y-s.y)*dy)/(dx*dx+dy*dy||1)))
        const distance=scale*Math.hypot(x-s.x-t*dx,y-s.y-t*dy)
        const radius=Math.max(s.r*size,s.line?2.5:4)
        // Prefer a nearby point to a line beneath it, then minimize distance.
        const score=(s.line?2:0)+distance/radius
        if(distance<=radius && score<best){best=score;winner=s}
      }
    }
    return winner
  }
  function draw() {
    const r=element.getBoundingClientRect()
    overlay.hidden=!element.checkVisibility({visibilityProperty:true})
    if(!r.width||!r.height||overlay.hidden)return
    if(overlay.width!==Math.ceil(r.width)||overlay.height!==Math.ceil(r.height)){
      overlay.width=Math.ceil(r.width);overlay.height=Math.ceil(r.height)
    }
    overlay.style.left=r.left+'px';overlay.style.top=r.top+'px'
    ctx.clearRect(0,0,overlay.width,overlay.height)
    for(const [key,ids] of Object.entries(chosen))for(const id of ids)
      for(const item of lookup.get(key+':'+id)||[]) highlight(item,'#08776d')
    if(focus>=0 && records[focus] && document.activeElement===element)
      highlight(records[focus],'#d36d1d')
  }
  function highlight(s,color) {
    const [x,y]=screen(s.x,s.y)
    ctx.strokeStyle=color;ctx.lineWidth=s.line?Math.max(3,s.r*size*2+2):2
    ctx.beginPath()
    if(s.line){ctx.moveTo(x,y);ctx.lineTo(...screen(s.u,s.v))}
    else ctx.arc(x,y,Math.max(6,s.r*size+3),0,Math.PI*2)
    ctx.stroke()
  }
  function show(item) {
    if(!item){tip.hidden=true;return}
    const [x,y]=screen((item.x+item.u)/2,(item.y+item.v)/2)
    const r=element.getBoundingClientRect()
    tip.hidden=false;tip.textContent=item.label
    tip.style.left=Math.max(5,Math.min(innerWidth-tip.offsetWidth-6,r.left+x+12))+'px'
    tip.style.top=Math.max(5,Math.min(innerHeight-tip.offsetHeight-6,r.top+y+12))+'px'
  }
  function activate(item,extend) {
    if(!item)return
    focus=item.order
    element.setAttribute('aria-label',item.label)
    const ids=chosen[item.table]||[]
    pick(item.table,ids.includes(item.index)?ids.filter(i=>i!==item.index):
      extend?[...ids,item.index]:[item.index])
  }
  function fromPointer(e) {
    const r=element.getBoundingClientRect()
    return hit(e.clientX-r.left,e.clientY-r.top)
  }
  let down
  element.addEventListener('pointermove',e=>{if(!e.buttons)show(fromPointer(e))},options)
  element.addEventListener('pointerleave',()=>show(null),options)
  element.addEventListener('pointerdown',e=>{down=[e.clientX,e.clientY]},options)
  element.addEventListener('click',e=>{
    if(down&&Math.hypot(e.clientX-down[0],e.clientY-down[1])>4)return
    const item=fromPointer(e)
    if(!item)return
    e.stopImmediatePropagation()
    element.focus({preventScroll:true})
    activate(item,e.shiftKey)
  },options)
  element.addEventListener('focus',()=>{if(focus<0)focus=0;draw()},options)
  element.addEventListener('blur',()=>{show(null);draw()},options)
  element.addEventListener('keydown',e=>{
    if(!records.length)return
    if(['Enter',' '].includes(e.key))activate(records[focus],e.shiftKey)
    else if(e.key==='Home')focus=0
    else if(e.key==='End')focus=records.length-1
    else if(['ArrowDown','ArrowRight'].includes(e.key))focus=(focus+1)%records.length
    else if(['ArrowUp','ArrowLeft'].includes(e.key))focus=(focus+records.length-1)%records.length
    else return
    e.preventDefault();e.stopImmediatePropagation()
    element.setAttribute('aria-label',records[focus].label)
    show(records[focus]);draw()
  },options)
  function transform(m,radiusScale=1) {
    if(!Array.isArray(m)||m.length!==6||!m.every(Number.isFinite)||!(radiusScale>0)||!Number.isFinite(radiusScale))
      throw Error('Invalid camera')
    const [a,b,c,d]=m
    const length=Math.hypot(a,b)
    if(length<0.001 || Math.abs(a*c+b*d)>1e-5*length**2 || Math.abs(length-Math.hypot(c,d))>length*1e-5)
      throw Error('Use a uniform zoom and rotation')
    matrix=[...m];scale=length;size=radiusScale
    draw()
  }
  function clear() {
    records.length=0;bins.clear();lookup.clear();focus=-1;cellEntries=0;maxRadius=0
    transform([1,0,0,1,0,0])
  }
  function observe() {
    const r=element.getBoundingClientRect()
    const drawable=element instanceof HTMLCanvasElement?element:element.querySelector('canvas:not([aria-hidden])')
    const shown=!!drawable && drawable.width>0 && drawable.height>0 &&
      element.checkVisibility({opacityProperty:true,visibilityProperty:true})
    const targets=[]
    const marks=records.map(s=>{
      const [x,y]=screen(s.x,s.y),[u,v]=screen(s.u,s.v),cx=(x+u)/2,cy=(y+v)/2
      const visible=shown && Math.min(x,u)<=r.width && Math.max(x,u)>=0 &&
        Math.min(y,v)<=r.height && Math.max(y,v)>=0 && Math.max(x,u)+r.left>=0 &&
        Math.max(y,v)+r.top>=0 && Math.min(x,u)+r.left<innerWidth && Math.min(y,v)+r.top<innerHeight
      if(visible&&targets.length<8&&!s.line&&hit(cx,cy)===s)targets.push([cx+r.left,cy+r.top,s.table,s.index,s.r])
      return {table:s.table,index:s.index,tag:'canvas',visible,center:[cx+r.left,cy+r.top],
        values:{...s.style,x:cx+r.left,y:cy+r.top,r:s.r*size,strokeWidth:s.r*size*2}}
    })
    return {targets,marks,keyboard:element.tabIndex>=0,active:document.activeElement===element}
  }
  const layer={draw,observe,dispose(){controller.abort();overlay.remove();surfaces.delete(layer)}}
  surfaces.add(layer)
  draw()
  return Object.freeze({point,segment,transform,clear})
}
if(required)Object.defineProperty(chart,'__slSurfaces',{value:()=>[...surfaces].map(s=>s.observe())})
