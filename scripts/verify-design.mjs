import { highlightReadback } from '../engine/verify/metrics/channels.mjs'

// Independent of technique names. Compare preflight observations with the
// Planner's observable contract. Neither a comment nor an SVG class is evidence.
function requireEvidence(ok, message) {
  if (!ok) throw Error('Design mismatch: ' + message)
}

// Playwright runs this function in the isolated frame before any hover/selection.
export function measureMarks(contracts) {
  const expected = new Map(contracts.map((c) => [c.table, c]))
  const measured = []
  for (const el of document.querySelectorAll('#chart [data-mark]')) {
    const [table, index] = el.getAttribute('data-mark').split(':')
    if (!expected.has(table)) continue
    const box = el.getBoundingClientRect()
    const css = getComputedStyle(el)
    const visible = (box.width || box.height) && box.right >= 0 && box.bottom >= 0 &&
      box.left <= innerWidth && box.top <= innerHeight &&
      el.checkVisibility({ opacityProperty: true, visibilityProperty: true })
    const values = {}
    for (const channel of Object.keys(expected.get(table).channels || {})) {
      if (channel === 'x') values.x = box.x + box.width / 2
      else if (channel === 'y') values.y = box.y + box.height / 2
      else if (channel === 'width' || channel === 'height') values[channel] = box[channel]
      else if (channel === 'r') values.r = Number.parseFloat(css.r)
      else if (channel === 'fill' || channel === 'stroke') values[channel] = css[channel]
      else values[channel] = Number.parseFloat(css[channel])
    }
    measured.push({table, index:Number(index), tag:el.localName, visible:!!visible, values,
      center:[box.x+box.width/2,box.y+box.height/2]})
  }
  return measured
}

function verifyChannel(marks, rows, channel, field, scale) {
  const categories = channel === 'fill' || channel === 'stroke'
  if (categories && scale?.type === 'highlight') {
    const visible = marks.filter(m => m.visible)
    const values = visible.map(m => rows[m.index][field])
    const paints = visible.map(m => m.values[channel])
    const {ok, matched} = highlightReadback(values, paints, scale)
    requireEvidence(ok, field + ' → ' + channel + ' must use ' + scale.color +
      ' on exactly the declared highlight values')
    return {channel, field, distinct:new Set(values).size, matched, test:'highlight'}
  }
  const byValue = new Map()
  for (const mark of marks) {
    const input = rows[mark.index][field]
    const output = mark.values[channel]
    const name = field + ' → ' + channel
    if (categories) {
      requireEvidence(input != null && output && output !== 'none' && output !== 'rgba(0, 0, 0, 0)',
        name + ' missing color or category')
    } else {
      requireEvidence(Number.isFinite(input) && Number.isFinite(output), name + ' requires numbers')
    }
    if (byValue.has(input)) {
      const old = byValue.get(input)
      requireEvidence(categories ? old === output : Math.abs(old - output) < 1e-3,
        name + ' inconsistent for equal values')
    } else byValue.set(input, output)
  }
  if (categories) {
    requireEvidence(new Set(byValue.values()).size === byValue.size, field + ' collapses categories')
  } else {
    const ordered = [...byValue].sort(([a], [b]) => a - b)
    for (let i = 1; i < ordered.length; i++) {
      const diff = ordered[i][1] - ordered[i-1][1]
      const down=scale?.range?(scale.range[1]-scale.range[0])*(scale.domain[1]-scale.domain[0])<0:channel==='y'
      requireEvidence(down ? diff < 0 : diff > 0, field + ' → ' + channel + ' order')
    }
  }
  return {channel, field, distinct:byValue.size, test:categories ? 'category' : 'rank'}
}

export function verifyDesign({design, tables, hierarchy}, audit, observed) {
  requireEvidence(audit && Array.isArray(audit.calls), 'browser observations missing')
  for (const api of design.primitives) {
    requireEvidence(audit.calls.includes(api), api + ' was not called. Invoke it directly. Reading a reference or calling a nested method does not count.')
  }
  const coverage = []
  for (const contract of design.marks) {
    const {table, tag, channels = {}} = contract
    const rows = tables[table]
    const marks = observed.filter((m) => m.table === table)
    requireEvidence(rows?.length && marks.length, table + ' is not represented')
    for (const m of marks) {
      requireEvidence(m.tag === tag, table + ' needs ' + tag + ', got ' + m.tag)
      requireEvidence(Number.isInteger(m.index) && rows[m.index], table + ' has an unbound row')
    }
    const covered = new Set(marks.filter((m) => m.visible).map((m) => m.index))
    const exceptions=new Set((contract.excluded||[]).filter(e=>!covered.has(e.index) && rows[e.index] &&
      e.reason?.trim() && ['aggregate','filter'].includes(e.kind)).map(e=>e.index))
    requireEvidence(covered.size>0 && covered.size+exceptions.size===rows.length,
      table + ': ' + covered.size + '/' + rows.length + ' visible rows')
    coverage.push({table, tag, rows:covered.size, channels:Object.entries(channels).map(
      ([ch, field]) => verifyChannel(marks, rows, ch, field, contract.scales?.[ch])
    )})
  }
  if (design.hierarchy) {
    requireEvidence(hierarchy && hierarchy.table === design.hierarchy.table &&
      hierarchy.field === design.hierarchy.field &&
      audit.groups === hierarchy.children.length &&
      audit.leaves === tables[hierarchy.table].length, 'group keys or original leaf indices were not consumed')
  }
  return {selected:design.selected, calls:audit.calls, coverage,
    ...(hierarchy ? {groups:audit.groups, leaves:audit.leaves} : {})}
}
