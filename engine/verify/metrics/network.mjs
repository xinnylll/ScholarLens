// Definitions fixed in docs/plan/p0.md §4 and docs/plan/overnight.md.
// Measure rendered screen-space polylines. Endpoints come from row identities,
// never by rounding screen coordinates. These are geometric proxies only.
const CELL=8, END=8, DEGREES=15, FIXED_WIDTH=1.5
const cosThreshold=Math.cos(DEGREES*Math.PI/180)
const distance=(a,b)=>Math.hypot(b[0]-a[0],b[1]-a[1])
const pair=(a,b)=>a<b?a+':'+b:b+':'+a
function disjoint(p,q) {
  return p.a!==q.a && p.a!==q.b && p.b!==q.a && p.b!==q.b
}
function intersects(p,q) {
  const px=p.x,py=p.y,qx=q.x,qy=q.y,dx=qx-px,dy=qy-py
  const det=p.dx*q.dy-p.dy*q.dx
  if(Math.abs(det)<1e-7) return false // collinear segments are handled by ambiguity
  const t=(dx*q.dy-dy*q.dx)/det, u=(dx*p.dy-dy*p.dx)/det
  return t>=-1e-7 && t<=1.0000001 && u>=-1e-7 && u<=1.0000001
}

function segments(path) {
  const parts=[]
  let total=0
  for(let i=1;i<path.points.length;i++){
    const start=path.points[i-1],end=path.points[i],len=distance(start,end)
    if(!len) continue
    const [x,y]=start,dx=end[0]-x,dy=end[1]-y
    parts.push({x,y,dx,dy,len,edge:path,middle:total+len/2,shared:false})
    total+=len
  }
  path.length=total
  path.chord=distance(path.points[0],path.points.at(-1))
  return parts
}

function distanceSquared(x,y,p) {
  const dx=x-p.x,dy=y-p.y
  const t=Math.max(0,Math.min(1,(dx*p.dx+dy*p.dy)/(p.len*p.len)))
  return (dx-t*p.dx)**2+(dy-t*p.dy)**2
}

// Pixel-center union of round-ended swept segments. Parallel buffers separate
// changes in trajectory from changes in stroke thickness or data weight.
function ink(samples,w,h) {
  const fixed=new Uint8Array(w*h),actual=new Uint8Array(w*h)
  let f=0,a=0
  for(const s of samples){
    const width=s.edge.stroke
    const radius=Math.max(width,FIXED_WIDTH)/2
    const x0=Math.max(0,Math.floor(s.x+Math.min(0,s.dx)-radius))
    const x1=Math.min(w-1,Math.ceil(s.x+Math.max(0,s.dx)+radius))
    const y0=Math.max(0,Math.floor(s.y+Math.min(0,s.dy)-radius))
    const y1=Math.min(h-1,Math.ceil(s.y+Math.max(0,s.dy)+radius))
    for(let y=y0;y<=y1;y++) for(let x=x0;x<=x1;x++) {
      const i=x+y*w,d=4*distanceSquared(x+0.5,y+0.5,s)
      if(d<=FIXED_WIDTH**2 && !fixed[i]) { fixed[i]=1;f++ }
      if(d<=width**2 && !actual[i]) { actual[i]=1;a++ }
    }
  }
  return {ink_pixels:f,weighted_pixels:a}
}

function spatial(samples,width) {
  const buckets=new Map(),centers=new Map(),crossing=new Set()
  const stride=Math.ceil(width/CELL)+4
  let eligible=0,work=0
  for(const s of samples){
    const x0=Math.floor((s.x+Math.min(0,s.dx)-1e-5)/CELL)
    const y0=Math.floor((s.y+Math.min(0,s.dy)-1e-5)/CELL)
    const x1=Math.floor((s.x+Math.max(0,s.dx)+1e-5)/CELL)
    const y1=Math.floor((s.y+Math.max(0,s.dy)+1e-5)/CELL)
    for(let i=x0;i<=x1;i++)for(let j=y0;j<=y1;j++){
      const key=i+j*stride
      const bucket=buckets.get(key)||[]
      // Fail explicitly on unbounded overlap instead of reporting sampled counts.
      if((work+=bucket.length)>6000000) return null
      for(const q of bucket) {
        if(disjoint(s.edge,q.edge) && intersects(s,q))
          crossing.add(pair(s.edge.index,q.edge.index))
      }
      bucket.push(s);buckets.set(key,bucket)
    }
    if(s.middle<END || s.edge.length-s.middle<END) continue
    eligible+=s.len
    const cx=Math.floor((s.x+s.dx/2)/CELL),cy=Math.floor((s.y+s.dy/2)/CELL)
    const key=cx+','+cy
    const group=centers.get(key)||[]
    for(const q of group) {
      if(disjoint(s.edge,q.edge) && Math.abs(q.dx*s.dx+q.dy*s.dy)>=cosThreshold*q.len*s.len)
        s.shared=q.shared=true
    }
    group.push(s);centers.set(key,group)
  }
  const shared=samples.reduce((sum,s)=>sum+(s.shared?s.len:0),0)
  return {edge_crossings:crossing.size,ambiguity:eligible?shared/eligible:null,
    ambiguous_length:shared,eligible_length:eligible}
}

function topology(nodes,paths) {
  // Stress over reachable pairs only. Scale hop distance by least squares.
  // This unweighted, undirected diagnostic is deliberately bounded and is
  // separate from the measures calculated by the analysis operators.
  if(nodes.length>400) return {stress:null,minimum_angle_deg:null}
  const byKey=new Map(nodes.map(n=>[n.key,n]))
  const neighbors=new Map(nodes.map(n=>[n.key,[]]))
  const rays=new Map(nodes.map(n=>[n.key,[]]))
  for(const e of paths) {
    if(!byKey.has(e.a)||!byKey.has(e.b))continue
    neighbors.get(e.a).push(e.b);neighbors.get(e.b).push(e.a)
    for(const [id,p,q] of [[e.a,e.points[0],e.points[1]],[e.b,e.points.at(-1),e.points.at(-2)]])
      rays.get(id).push(Math.atan2(q[1]-p[1],q[0]-p[0]))
  }
  let rr=0,rd=0,dd=0,min=Infinity
  for(const node of nodes) {
    const sorted=rays.get(node.key).sort((a,b)=>a-b)
    if(sorted.length>1) for(let i=0;i<sorted.length;i++)
      min=Math.min(min,(sorted[i+1]??(sorted[0]+2*Math.PI))-sorted[i])
    const seen=new Set([node.key]),queue=[[node.key,0]]
    for(const [key,hops] of queue) {
      for(const other of neighbors.get(key)) {
        if(seen.has(other))continue
        seen.add(other)
        const m=byKey.get(other),d=hops+1,r=Math.hypot(node.x-m.x,node.y-m.y)
        queue.push([other,d])
        rr+=r*r;rd+=r*d;dd+=d*d
      }
    }
  }
  return {stress:dd&&rr?Math.sqrt(Math.max(0,1-rd*rd/(dd*rr))):null,
    minimum_angle_deg:isFinite(min)?min*180/Math.PI:null}
}

export function networkMetrics(scene,tables,spec,baseline) {
  if(!spec || !Array.isArray(tables[spec.edges]) || !Array.isArray(tables[spec.table]))return null
  const edgeRows=tables[spec.edges], nodeRows=tables[spec.table]
  const paths=scene.paths.filter(e=>edgeRows[e.index]).map(e=>({...e,
    a:edgeRows[e.index][spec.source],b:edgeRows[e.index][spec.target]}))
  const nodes=scene.nodes.filter(n=>nodeRows[n.index]).map(n=>({...n,key:nodeRows[n.index][spec.key]}))
  const basics={
    limits:{sample_px:scene.spacing,grid_px:CELL,angle_deg:DEGREES,endpoint_px:END,stroke_px:FIXED_WIDTH},
    edge_coverage:edgeRows.length?new Set(paths.map(p=>p.index)).size/edgeRows.length:null,
    ink_ratio:null,weighted_ink_ratio:null,ambiguity:null,edge_crossings:null,node_overlap:null,
    baseline_id:null,
  }
  if(scene.raster) return {...basics,edge_coverage:null,
    unavailable:'Raster frame. Registered row coverage is available under bindings. SVG path diagnostics do not apply.'}
  if(!paths.length) return {...basics,edge_coverage:null,unavailable:'No visible path marks'}
  if(scene.capped || paths.some(p=>p.stroke>32) || paths.length>2000 || nodes.length>1000)
    return {...basics,unavailable:'Geometry budget exceeded'}
  const samples=paths.flatMap(segments)
  if(!samples.length || samples.length*(nodes.length+scene.labels.length)>25000000)
    return {...basics,unavailable:'Insufficient geometry or work limit'}
  const spatialResult=spatial(samples,scene.width)
  if(!spatialResult) return {...basics,unavailable:'Pairwise work limit'}
  const pixels=ink(samples,scene.width,scene.height)
  const nodeHits=new Set(), labelHits=new Set()
  let overlaps=0,possible=0,coveredLabels=0
  for(const a of nodes) {
    for(const b of nodes) if(a.index<b.index && Math.hypot(a.x-b.x,a.y-b.y)<a.r+b.r) overlaps++
    for(const t of scene.labels) if(Math.hypot(Math.max(t.left-a.x,0,a.x-t.right),
      Math.max(t.top-a.y,0,a.y-t.bottom))<a.r)coveredLabels++
  }
  for(const s of samples) {
    for(const n of nodes){
      if(n.key===s.edge.a||n.key===s.edge.b)continue
      if(distanceSquared(n.x,n.y,s)<(n.r+s.edge.stroke/2)**2) nodeHits.add(n.index+':'+s.edge.index)
    }
    for(let i=0;i<scene.labels.length;i++) {
      const t=scene.labels[i], x=s.x+s.dx/2,y=s.y+s.dy/2
      if(x>t.left&&x<t.right&&y>t.top&&y<t.bottom) labelHits.add(i+':'+s.edge.index)
    }
  }
  for(let i=0;i<paths.length;i++)for(let j=0;j<i;j++)if(disjoint(paths[i],paths[j]))possible++
  const lengths=paths.map(p=>p.length)
  const mean=lengths.reduce((a,b)=>a+b,0)/lengths.length
  const detours=paths.filter(p=>p.chord>1e-6).map(p=>p.length/p.chord)
  const base=baseline?.network
  const comparable=base?.ink_pixels && base?.weighted_pixels && scene.width===baseline.width &&
    scene.height===baseline.height && JSON.stringify(base.limits)===JSON.stringify(basics.limits) &&
    base.edge_coverage===1 && basics.edge_coverage===1
  return {...basics,...spatialResult,...pixels,...topology(nodes,paths),
    node_overlap:overlaps,node_edge_occlusion:nodeHits.size,label_edge_occlusion:labelHits.size,
    label_node_occlusion:coveredLabels,possible_crossings:possible,
    crossing_rate:possible?spatialResult.edge_crossings/possible:null,
    edge_length_cv:mean?Math.sqrt(lengths.reduce((a,b)=>a+(b-mean)**2,0)/lengths.length)/mean:null,
    detour:detours.length?detours.reduce((a,b)=>a+b,0)/detours.length:null,
    baseline_id:comparable?baseline.id:null,
    ink_ratio:comparable?pixels.ink_pixels/base.ink_pixels:null,
    weighted_ink_ratio:comparable?pixels.weighted_pixels/base.weighted_pixels:null}
}
