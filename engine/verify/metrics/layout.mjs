// These are audit heuristics, not claims about perceptual performance.
// A label pair counts when bounding boxes share >15% of the smaller area.
function labelGeometry(labels,w,h) {
  const collisions=new Set()
  let overlaps=0,clipped=0,lowContrast=0
  for(let i=0;i<labels.length;i++) {
    const a=labels[i]
    if(a.clipped||a.left < -3 || a.top < -3 || a.right>w+3 || a.bottom>h+3) clipped++
    if(whiteContrast(a.color)<(a.font>=24?3:4.5)) lowContrast++
    for(let j=0;j<i;j++){
      const b=labels[j]
      const dx=Math.min(a.right,b.right)-Math.max(a.left,b.left)
      const dy=Math.min(a.bottom,b.bottom)-Math.max(a.top,b.top)
      if(dx>0 && dy>0 && dx*dy>0.15*Math.min(a.width*a.height,b.width*b.height)){
        overlaps++;collisions.add(i);collisions.add(j)
      }
    }
  }
  return {labels:labels.length,clipped,low_contrast_on_white:lowContrast,label_overlap:overlaps,
    overlapping_label_fraction:labels.length?collisions.size/labels.length:null}
}

function rgb(color) {
  if(!/^rgb/.test(color||'')) return null
  return color.match(/[\d.]+/g)?.slice(0,3).map(Number)??null
}

// sRGB luminance and contrast against the default white chart surface.
// Colored backdrops require manual review.
function whiteContrast(color) {
  const c=rgb(color)
  if(!c)return Infinity
  const [r,g,b]=c.map(v=>v/255<=0.04045?v/(255*12.92):((v/255+0.055)/1.055)**2.4)
  return 1.05/(0.2126*r+0.7152*g+0.0722*b+0.05)
}

export function colorRisk(marks) {
  // A red/green-channel collapse stress test. Report risk only, not a
  // clinical color-vision model or an accessibility certification.
  const colors=[...new Set(marks.flatMap(m=>[m.values.fill,m.values.stroke]))]
    .map(rgb).filter(Boolean)
  let near=0
  if(colors.length>256)return null
  for(let i=0;i<colors.length;i++) for(let j=0;j<i;j++){
    const [r,g,b]=colors[i], [x,y,z]=colors[j]
    if(Math.hypot((r+g-x-y)/2,b-z)<12)near++
  }
  return near
}

function number(text) {
  if(!/^[+−-]?(\d+(\.\d*)?|\.\d+)\s*%?$/.test(text))return null
  return parseFloat(text.replace('−','-'))
}

function scaleAudit(scene,design){
  const ticks=scene.labels.filter(t=>t.tick && t.axis!=='x' && number(t.text)!=null)
  const vertical=ticks.filter(t=>t.axis==='y' ||
    ticks.some(u=>Math.abs(u.right-t.right)<2 && Math.abs(u.y-t.y)>5))
  const observed=vertical.map(t=>number(t.text))
  const axis=design?.axis
  const quantitative=Array.isArray(axis?.domain) && axis.domain.every(Number.isFinite)
  const domain=quantitative?axis.domain:observed.length>=2?[Math.min(...observed),Math.max(...observed)]:null
  const hasNote=scene.labels.some(t=>/truncat|zoomed|axis (starts|range)|non.zero baseline|截断|纵轴范围|非零起点/i.test(t.text))
  const range=domain && (Math.min(...domain)>0 || Math.max(...domain)<0)
  return {domain,domain_source:quantitative?'declared':domain?'visible ticks':null,
    truncated_axis:domain?range&&!hasNote:null,axis_annotation:hasNote,
    zero_baseline:domain&&axis?.magnitude?!range:null}
}

export function analyzeLayout(scene,design,observed,tables) {
  const issues=new Set()
  const labels=labelGeometry(scene.labels,scene.width,scene.height)
  const first=design?.marks?.[0]
  const rows=tables?.[first?.table]||[]
  const magnitude=first?.tag==='rect' && Boolean(first.channels?.height)
  const axes=scaleAudit(scene,{...design,axis:{...design?.axis,magnitude:magnitude||design?.axis?.magnitude}})
  const discrete=design?.axis?.discrete===true || (!design?.marks?.[1] && rows.length>1 &&
    rows.every(row=>Number.isInteger(row.year)) && new Set(rows.map(row=>row.year)).size===rows.length)
  const measures=scene.rects.filter(r=>r.width>0&&r.height>0).map(r=>Math.max(r.width/r.height,r.height/r.width))
  if(labels.label_overlap)issues.add('label_overlap')
  if(labels.low_contrast_on_white)issues.add('contrast')
  if(labels.clipped||scene.outside||scene.scroll)issues.add('overflow')
  if(scene.unregistered)issues.add('unregistered_mark')
  if(scene.keyboard<scene.visible)issues.add('keyboard')
  if(discrete && scene.smooth)issues.add('discrete_smoothing')
  if(axes.truncated_axis)issues.add('truncated_axis')
  if(axes.zero_baseline===false)issues.add('zero_baseline')
  if(design?.axis?.compare) {
    const [lower,upper]=design.axis.interval||[]
    const primary=design.marks[0]?.table
    const ranges=new Map(scene.ranges.map(r=>[r.id,r]))
    const bound=observed.filter(m=>m.table===primary&&m.visible)
    if(!bound.length || !bound.every(m=>{
      const item=tables[primary]?.[m.index]
      const r=ranges.get(primary+':'+m.index)
      if(!item||!r||!m.center||!Number.isFinite(item[lower])||!Number.isFinite(item[upper]))return false
      return item[lower]<=item[upper] && (r.height>0||item[lower]===item[upper]) &&
        Math.abs(r.x-m.center[0])<2 && r.top<=m.center[1]+1 && r.bottom>=m.center[1]-1
    }))issues.add('missing_interval')
  }
  const colors=colorRisk(observed)
  if(colors)issues.add('color_collision')
  const centroids=new Set()
  let duplicates=0,n=0
  for(const item of observed) {
    if(!item.visible||!item.center) continue
    const key=item.table+'|'+item.center.map(Math.round).join(',')
    if(centroids.has(key)) duplicates++
    centroids.add(key);n++
  }
  if(duplicates)issues.add('overdraw')
  // Absolute slope in screen space is only meaningful for ordered samples.
  const positions=discrete?observed.filter(m=>m.visible&&m.center&&m.table===design.marks[0].table)
    .map(m=>m.center).sort((a,b)=>a[0]-b[0]):[]
  const angles=positions.slice(1).map(([x,y],i)=>
    Math.atan2(Math.abs(y-positions[i][1]),x-positions[i][0])*180/Math.PI)
  return {...labels,...axes,discrete_smoothing:discrete?scene.smooth:null,
    overflow:scene.outside,scroll:scene.scroll,keyboard:scene.keyboard,
    color_collision:colors,overdraw:n?duplicates/n:null,aspect_ratio:measures.length?Math.max(...measures):null,
    mean_slope_deg:angles.length?angles.reduce((a,b)=>a+b,0)/angles.length:null,
    issues:[...issues]}
}
