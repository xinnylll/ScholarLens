// Tied midranks for Spearman correlation. Monotonicity alone cannot verify
// physical units, so a declared scale is also inverted at every visible mark.
function ranks(values) {
  const order=values.map((v,i)=>({v,i})).sort((a,b)=>a.v-b.v)
  const result=Array(values.length)
  for(let i=0;i<order.length;) {
    let j=i+1
    while(j<order.length && order[j].v===order[i].v) j++
    for(let k=i;k<j;k++) result[order[k].i]=(i+j-1)/2
    i=j
  }
  return result
}
export function spearman(x,y) {
  if(x.length<2 || x.length!==y.length) return null
  const a=ranks(x), b=ranks(y), m=(x.length-1)/2
  let ab=0, aa=0, bb=0
  for(let i=0;i<a.length;i++) {
    aa+=(a[i]-m)**2; bb+=(b[i]-m)**2; ab+=(a[i]-m)*(b[i]-m)
  }
  return aa && bb ? ab/Math.sqrt(aa*bb) : null
}

// Compare the declared focus set with browser paint. No predicate is inferred from pixels.
function opaqueRGB(value) {
  if (typeof value !== 'string') return null
  const hex = /^#([0-9a-f]{6})$/i.exec(value)
  if (hex) return parseInt(hex[1], 16)
  const rgb = /^rgb\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*\)$/i.exec(value)
  if (!rgb) return null
  const [r,g,b] = rgb.slice(1).map(Number)
  return Math.max(r,g,b) <= 255 ? (r*256+g)*256+b : null
}

export function highlightReadback(values, pixels, scale) {
  const wanted = new Set(scale.values)
  const found = new Set()
  const color = opaqueRGB(scale.color)
  const observed = new Map()
  let matched = 0
  let ok = color !== null && wanted.size > 0 && wanted.size === scale.values.length
  for (let i=0; i<values.length; i++) {
    const value = values[i], paint = opaqueRGB(pixels[i])
    if (paint === null || value == null || (paint === color) !== wanted.has(value)) ok = false
    if (observed.has(value) && observed.get(value) !== paint) ok = false
    observed.set(value,paint)
    if (wanted.has(value)) {
      found.add(value)
      if (paint === color) matched++
    }
  }
  return {matched,ok:ok && found.size === wanted.size && matched < values.length}
}

function readChannel(marks,rows,channel,field,scale) {
  const values=marks.map(m=>rows[m.index][field]), pixels=marks.map(m=>m.values[channel])
  const incoming=new Map(), outgoing=new Set(pixels)
  let consistent=true
  for(let i=0;i<values.length;i++) {
    const a=values[i],b=pixels[i]
    if(incoming.has(a)&&incoming.get(a)!==b) consistent=false
    incoming.set(a,b)
  }
  const summary={channel,field,distinct:incoming.size,marks:marks.length}
  if(channel==='fill'||channel==='stroke') {
    if(scale?.type==='highlight') {
      return {...summary,mode:'highlight',colors:outgoing.size,...highlightReadback(values,pixels,scale)}
    }
    const present=pixels.every(v=>v && v!=='none' && v!=='rgba(0, 0, 0, 0)')
    const palette=scale?.palette
    const matching=!palette || pixels.every((v,i)=>palette[values[i]]===v)
    return {...summary,mode:palette?'palette':'category',colors:outgoing.size,
      ok:present && matching && consistent && !values.includes(null) && incoming.size===outgoing.size}
  }
  if(![...values,...pixels].every(Number.isFinite))return {...summary,mode:'invalid',ok:false}
  const sign=scale?.range?Math.sign(scale.range[1]-scale.range[0])*Math.sign(scale.domain[1]-scale.domain[0])
    : channel==='y'?-1:1
  const rank=spearman(values,pixels.map(p=>sign*p))
  const ok=consistent && (incoming.size<=1 || (rank!==null && rank>=0.99))
  if(!scale?.domain || !scale?.range) return {...summary,mode:'rank',rank,ok}
  const [min,max]=scale.domain,[start,end]=scale.range
  const decoded=pixels.map(p=>{
    const t=(p-start)/(end-start)
    return scale.type==='sqrt'?(Math.sqrt(min)+t*(Math.sqrt(max)-Math.sqrt(min)))**2:min+t*(max-min)
  })
  const maxError=Math.max(...decoded.map((v,i)=>Math.abs(v-values[i])))
  const tolerance=scale.tolerance??1e-3
  return {...summary,mode:scale.type,rank,maxError,tolerance,
    ok:ok && Number.isFinite(maxError) && maxError<=tolerance}
}

export function channels(design,tables,marks) {
  const tablesRead=[],encodings=[],issues=new Set()
  for(const contract of design?.marks||[]) {
    const {table,excluded=[]}=contract
    const rows=tables[table]||[]
    const bound=marks.filter(m=>m.table===table && m.visible)
    const valid=bound.filter(m=>Number.isInteger(m.index) && m.index>=0 && m.index<rows.length)
    const covered=new Set(valid.map(m=>m.index))
    const exempt=new Set(excluded.filter(e=>Number.isInteger(e.index)&&e.index>=0 && e.index<rows.length &&
      ['filter','aggregate'].includes(e.kind) && e.reason?.trim() && !covered.has(e.index)).map(e=>e.index))
    const total=rows.length, count=covered.size
    if(!count || valid.length!==bound.length || count+exempt.size!==total || exempt.size!==excluded.length)
      issues.add('coverage')
    tablesRead.push({table,total,visible:bound.length,covered:count,excluded:exempt.size,
      coverage:total?count/total:null,accounted:total?(count+exempt.size)/total:null})
    for(const [channel,field] of Object.entries(contract.channels||{})){
      const report=readChannel(valid,rows,channel,field,contract.scales?.[channel])
      if(!report.ok) issues.add('encoding')
      if(report.colors>12) issues.add('category_overload')
      encodings.push({table,...report})
    }
  }
  return {bindings:tablesRead,encodings,issues:[...issues]}
}
