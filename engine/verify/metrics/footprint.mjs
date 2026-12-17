// Work in CSS pixels on the first stable frame. The rectangle is a layout
// diagnostic, not the fraction of ink, graph density or a human rating.
export const MIN_COMPONENT_SHARE = 0.30

// A linear weak-connectivity pass over the declared data, independent of the
// layout and its ordering. Duplicate IDs and unknown endpoints are ambiguous.
function components(rows, links, spec) {
  const byId = new Map()
  for (const [i, row] of rows.entries()) {
    const key = row[spec.key]
    if (key == null || byId.has(key)) return null
    byId.set(key, i)
  }
  const neighbors = rows.map(() => [])
  for (const row of links) {
    const i = byId.get(row[spec.source]), j = byId.get(row[spec.target])
    if (i == null || j == null) return null
    neighbors[i].push(j)
    neighbors[j].push(i)
  }
  const seen = new Set(), groups = []
  for (let i = 0; i < rows.length; i++) {
    if (seen.has(i)) continue
    const members = [i]
    let degree = 0
    seen.add(i)
    for (const j of members) {
      degree += neighbors[j].length
      for (const k of neighbors[j]) {
        if (seen.has(k)) continue
        members.push(k)
        seen.add(k)
      }
    }
    groups.push({members, edges:degree / 2})
  }
  return groups.sort((a,b) => b.members.length - a.members.length)
}

const clean = s => String(s ?? '').trim().normalize('NFKC').replace(/\s+/gu,' ')

// Count unique names, not DOM labels. One name cannot earn credit twice via
// a second text element, legend entry or repeated label in the same view.
function visibleNames(scene, rows, field, plot) {
  if (!field) return null
  const candidates = new Set(rows.map(r=>clean(r[field])).filter(Boolean))
  if (candidates.size < 2) return null
  const labels = new Set()
  for (const t of scene.labels) {
    if (t.plot !== plot || t.tick || t.clipped || (t.screenFont ?? t.font) < 11 || t.left < -1 ||
        t.top < -1 || t.right > scene.width+1 || t.bottom > scene.height+1) continue
    const name = clean(t.text)
    if (candidates.has(name)) labels.add(name)
  }
  return labels.size
}

export function componentGeometry(scene, rows, links, spec, contract) {
  if (scene.raster || !scene.plots?.length || !rows.length || !links.length ||
      rows.length > 1000 || links.length > 2000 || scene.nodes.length !== rows.length) return null
  const nodes = new Map(scene.nodes.map(n=>[n.index,n]))
  if (nodes.size !== rows.length || rows.some((_,i)=>!nodes.has(i))) return null
  const groups = components(rows,links,spec)
  if (!groups?.length || groups[0].members.length === groups[1]?.members.length) return null
  const {members, edges} = groups[0]
  const first = nodes.get(members[0]).plot
  const plot = scene.plots[first]
  if (!plot || !(plot.width > 0 && plot.height > 0) || scene.nodes.some(n=>n.plot!==first)) return null

  let left = Infinity, top = Infinity, right = -Infinity, bottom = -Infinity
  for (const i of members) {
    const n = nodes.get(i)
    if (!n.bounds) return null
    const b = n.bounds
    const l = Math.max(plot.left,b.left), t = Math.max(plot.top,b.top)
    const r = Math.min(plot.right,b.right), d = Math.min(plot.bottom,b.bottom)
    if (!(r > l && d > t)) return null
    left = Math.min(left,l)
    top = Math.min(top,t)
    right = Math.max(right,r)
    bottom = Math.max(bottom,d)
  }
  const share = (right-left)*(bottom-top)/(plot.width*plot.height)
  const axes = contract?.channels
  // A fixed data axis constrains placement. Do not distort it to satisfy a
  // packing preference. Small or balanced components have no area quota.
  const eligible = members.length >= 8 && members.length*2 > rows.length &&
    edges*2 >= links.length && !axes?.x && !axes?.y
  return {
    rule:1, components:groups.length, isolates:groups.filter(g=>g.edges===0).length,
    nodes:members.length, edges, plot:[plot.left,plot.top,plot.right,plot.bottom],
    bounds:[left,top,right,bottom], share,
    threshold:eligible ? MIN_COMPONENT_SHARE : null,
    direct_names:visibleNames(scene,rows,contract?.labelField,first),
  }
}
