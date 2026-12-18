function render({ container, tables, grammar, width, height, d3, mark, pick, relation }) {
  const spec = grammar
  const primary = spec.marks[0], rows = tables[primary.table], titles = spec.titles
  const ink = '#183852', muted = '#456177', teal = spec.accent || '#097d76', pale = '#dce9ea'
  const compact = width < 560
  const svg = d3.select(container).append('svg').attr('width', width).attr('height', height)
    .attr('viewBox', [0, 0, width, height].join(' ')).attr('aria-label', titles.y + ' · ' + titles.x)
  const font = compact ? 12 : 13
  function shorten(s, size) {
    let len = 0, out = ''
    for (const ch of String(s)) {
      len += ch.charCodeAt(0) > 255 ? font * 1.15 : font * .62
      if (len > size - 6) return out + '…'
      out += ch
    }
    return out
  }
  function note(x, y, s, max, align = 'start', strong = false) {
    const el = svg.append('text').attr('x', x).attr('y', y).attr('fill', strong ? ink : muted)
      .attr('font-size', font).attr('font-weight', strong ? 650 : 450)
      .attr('text-anchor', align).attr('pointer-events', 'none')
      .text(shorten(s, Math.max(max, 12)))
    el.append('title').text(s)
    return el
  }
  function format(v, unit = '', tiny = false) {
    if (v == null) return '—'
    if (typeof v !== 'number') return String(v)
    const text = Math.abs(v) >= (tiny ? 100000 : 1e9) || (v && Math.abs(v) < .001)
      ? d3.format(tiny ? '.3~s' : '.6~g')(v) : d3.format(tiny ? ',.4~g' : ',.6~g')(v)
    return unit === '%' ? text + unit : unit + text
  }
  const palette = ['#117e78', '#535fa4', '#c16a16', '#a34d78', '#457630', '#23659c', '#6b4286', '#9b4737', '#406577']
  const hue = primary.channels.fill, size = primary.channels.r
  const groups = hue ? Array.from(new Set(rows.map(r => r[hue]))).sort(d3.ascending) : []
  const colors = groups.map((_, i) => i < palette.length ? palette[i] : d3.hsl(i * 137.5 % 360, .48, .4).formatHex())
  const color = d3.scaleOrdinal(groups, colors)
  const maxRadius = spec.forces ? (compact ? 12 : 16) : (compact ? 7 : 9)
  const radius = d3.scaleSqrt().domain([titles.countSize ? 1 : 0, size ? d3.max(rows, r => r[size]) || 1 : 1])
    .range([spec.radius || 3.5, maxRadius])
  // Chromium reports bounding boxes in single-precision CSS coordinates.
  // A shared subpixel grid keeps equal centers equal across different radii.
  const pixel = v => Math.round(v * 4096) / 4096
  const rad = r => pixel(size ? radius(r[size]) : spec.radius)
  const shade = spec.shade && d3.scaleSequential(d3.interpolateGnBu)
    .domain([0, d3.max(rows, r => r[spec.shade]) || 1])
  const fill = r => hue ? color(r[hue]) : shade ? shade(r[spec.shade]) : teal
  let header = 6
  if (hue) {
    const perRow = Math.max(2, Math.floor((width - 24) / 115))
    const cells = Math.min(groups.length, perRow * 2)
    const span = (width - 24) / Math.min(perRow, cells)
    const hidden = groups.length > cells
    const legend = svg.append('g')
    groups.slice(0, hidden ? cells - 1 : cells).forEach((key, i) => {
      const x = 12 + span * (i % perRow), y = 18 + Math.floor(i / perRow) * 23
      const label = (spec.forces ? 'Group ' : '') + key
      const g = legend.append('g').attr('transform', 'translate(' + x + ',' + y + ')')
        .attr('tabindex', 0).attr('role', 'button').attr('aria-label', 'Select ' + label)
        .style('cursor', 'pointer')
      g.append('circle').attr('r', 5).attr('cx', 6).attr('fill', color(key))
      g.append('text').attr('x', 17).attr('y', 4).attr('font-size', font).attr('font-weight', 550)
        .attr('fill', ink).text(shorten(label, span - 23))
      g.append('title').text('Select ' + titles.color + ' · ' + key)
      const select = () => pick(primary.table, rows.flatMap((r, j) => r[hue] === key ? [j] : []))
      g.on('click', select).on('keydown', e => {
        if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); select() }
      })
    })
    header += Math.ceil(cells / perRow) * 23 + 8
    if (hidden) note(width - 14, header - 14, '+' + (groups.length - cells + 1) + ' groups', span - 10, 'end')
  }
  const marginLeft = spec.y?.type === 'band'
    ? Math.min(compact ? 100 : 165, width * .27) : compact ? 62 : 82
  const marginRight = spec.endValues ? (compact ? 61 : 87) : compact ? 24 : 42
  const x0 = marginLeft, x1 = width - marginRight
  const y0 = header + 42, y1 = height - (compact ? 64 : 67)
  const scales = {}
  function makeScale(specification, start, end, ticks) {
    const k = specification.field
    const startField = specification.min || k, endField = specification.max || k
    const extent = [d3.min(rows, r => r[startField]), d3.max(rows, r => r[endField])]
    if (specification.type === 'band') {
      const domain = Array.from(new Set(rows.map(r => r[k]))).sort(d3.ascending)
      const names = new Map(rows.map(r => [r[k], r[specification.labels]]))
      const scale = d3.scaleBand(domain, [start, end]).padding(spec.shade ? .035 : .24)
      return {scale, map: r => scale(r[k]) + scale.bandwidth() / 2, names, band: scale.bandwidth()}
    }
    if (specification.type === 'utc') {
      const scale = d3.scaleUtc(extent, [start + 7, end - 7])
      const dates = new Map(rows.map(r => [r[k], r[specification.labels]]))
      return {scale, map: r => scale(r[k]), dates}
    }
    let [lo, hi] = extent
    if (specification.zero) { lo = Math.min(0, lo); hi = Math.max(0, hi) }
    if (lo === hi) {
      const space = Math.abs(hi) * .05 || 1
      if (!specification.zero) lo -= space
      hi += space
    }
    if (!specification.zero && !specification.domain && !specification.min) {
      const pad = (hi - lo) * .05
      lo -= pad
      hi += pad
    }
    const scale = d3.scaleLinear(specification.domain || [lo, hi], [start, end])
    if (!specification.domain && !specification.min) scale.nice(ticks)
    return {scale, map: r => pixel(scale(r[k]))}
  }
  function axes() {
    const nx = Math.max(2, Math.floor((x1 - x0) / (compact ? 68 : 94)))
    const ny = Math.max(2, Math.min(8, Math.floor((y1 - y0) / 54)))
    scales.x = makeScale(spec.x, x0, x1, nx)
    scales.y = makeScale(spec.y, y1, y0, ny)
    const horizontal = spec.span === 'x'
    const plotWidth = x1 - x0
    function axis(k, ticks, sideways, step) {
      const model = spec[k], item = scales[k]
      const scale = item.scale, unit = (model.title || k) === 'x' ? titles.xUnit : titles.unit
      const axis = sideways ? d3.axisBottom(scale) : d3.axisLeft(scale)
      const domain = scale.domain()
      const captionSize = sideways ? plotWidth / Math.min(ticks, domain.length) : marginLeft - 17
      const isGrid = spec.guides ? spec.guides.includes(k) : !item.names && !item.dates && (sideways === horizontal)
      axis.tickSizeOuter(0).tickSizeInner(isGrid ? -step : 0).tickPadding(10)
      if (item.names) {
        const every = Math.max(1, Math.ceil(domain.length / ticks))
        const show = sideways ? domain.filter((d, i) => i % every === 0) : domain
        axis.tickValues(show).tickFormat(d => shorten(item.names.get(d), captionSize - 4))
      } else if (item.dates) {
        const keys = Array.from(item.dates.keys())
        const gap = plotWidth / (ticks + .5)
        const positions = []
        keys.forEach((v, i) => {
          if (!i || i === keys.length - 1 ||
             (scale(v) - scale(positions.at(-1)) >= gap && scale(keys.at(-1)) - scale(v) >= gap)) positions.push(v)
        })
        const isFull = keys.some(v => item.dates.get(v).length > 10)
        const sameDay = d3.utcFormat('%Y-%m-%d')(new Date(keys[0])) === d3.utcFormat('%Y-%m-%d')(new Date(keys.at(-1)))
        axis.tickValues(positions.map(v => new Date(v))).tickFormat(v => {
          const raw = item.dates.get(+v)
          if (isFull && sameDay) return raw.slice(11, 19) || '00:00'
          return raw.length > 7 ? d3.utcFormat(compact ? '%y/%m/%d' : '%Y-%m-%d')(v) : raw
        })
      } else {
        const values = scale.ticks(ticks)
        axis.tickValues(values).tickFormat(d => titles.fraction && k === 'y'
          ? d3.format('.0%')(d) : format(d, unit, true))
      }
      const g = svg.append('g').attr('data-axis', k)
        .attr('transform', 'translate(' + (sideways ? 0 : x0) + ',' + (sideways ? y1 : 0) + ')').call(axis)
      g.select('.domain').attr('stroke', '#a7bfc7')
      g.selectAll('.tick line').attr('stroke', d => +d === 0 ? '#9eb4bc' : pale)
      g.selectAll('.tick text').attr('font-size', font).attr('fill', muted)
      if (item.names) g.selectAll('.tick').attr('class', 'category-tick')
      if (sideways) {
        const texts = g.selectAll('text').nodes()
        if (texts.length > 1) {
          const first = texts[0], last = texts.at(-1)
          if (first.getBoundingClientRect().left < 3) d3.select(first).attr('text-anchor', 'start')
          if (last.getBoundingClientRect().right > width - 4) d3.select(last).attr('text-anchor', 'end')
        }
      }
    }
    axis('x', nx, true, y1 - y0)
    axis('y', ny, false, plotWidth)
    const yDomain = scales.y.scale.domain()
    const zoomed = !scales.y.names && (yDomain[0] > 0 || yDomain.at(-1) < 0)
    const noteText = zoomed ? 'Axis range ' + format(yDomain[0], '', true) + ' – ' +
      format(yDomain.at(-1), '', true) : ''
    const sideText = noteText || (spec.axis?.interval ? '95% interval' : spec.shade ? 'Darker cells · more records' : '')
    const reserve = sideText ? Math.min(width * .58, sideText.length * font * .68 + 16) : 0
    const yTitle = spec.y.title || 'y', xTitle = spec.x.title || 'x'
    note(12, header + 16, titles[yTitle], width - 36 - reserve, 'start', true)
    if (sideText) note(width - 12, header + 16, sideText, reserve, 'end')
    note((x0 + x1) / 2, height - 14, titles[xTitle], Math.min(width - 26, plotWidth + 35), 'middle', true)
    if (spec.span) {
      const zero = scales[spec.span].scale(0)
      svg.append('line').attr('x1', horizontal ? zero : x0).attr('x2', horizontal ? zero : x1)
        .attr('y1', horizontal ? y0 : zero).attr('y2', horizontal ? y1 : zero)
        .attr('stroke', '#758e9a').attr('stroke-width', 1.2)
    }
  }

  function place() {
    const f = spec.forces
    const nodes = rows.map(r => ({...r}))
    const links = tables[relation.edges].map(r => ({source:r[relation.source], target:r[relation.target]}))
    const charge = d3.forceManyBody().strength(f.charge)
    const attraction = d3.forceLink(links).id(r => r[relation.key]).distance(f.distance)
    const simulation = d3.forceSimulation(nodes).stop().randomSource(d3.randomLcg(f.seed))
      .force('links', attraction).force('charge', charge)
      .force('avoid', d3.forceCollide(r => rad(r) + f.padding).iterations(3))
      .force('x', d3.forceX(0).strength(.04)).force('y', d3.forceY(0).strength(.04))
    simulation.tick(f.ticks)
    const pad = maxRadius + 10
    const sx = d3.scaleLinear(d3.extent(nodes, d => d.x), [pad, width - pad])
    const sy = d3.scaleLinear(d3.extent(nodes, d => d.y), [header + pad, height - pad - 22])
    const points = new Map(nodes.map(r => [r[relation.key], [sx(r.x), sy(r.y)]]))
    scales.x = {map: r => points.get(r[relation.key])[0]}
    scales.y = {map: r => points.get(r[relation.key])[1]}
    note(width / 2, height - 10, 'Larger circles show higher betweenness', width - 20, 'middle')
    return points
  }
  const points = spec.forces ? place() : axes()
  const X = scales.x.map, Y = scales.y.map
  if (spec.join) {
    const path = d3.line().x(X).y(Y)
    const segments = []
    rows.forEach(r => {
      if (!segments.length || r[spec.join.break]) segments.push([])
      segments.at(-1).push(r)
    })
    svg.append('g').selectAll('path').data(segments.filter(arr => arr.length > 1)).join('path')
      .attr('d', path).attr('stroke', teal).attr('stroke-width', 2.2).attr('stroke-linejoin', 'round')
      .attr('fill', 'none').attr('pointer-events', 'none')
  }
  if (spec.axis?.interval) {
    const [low, high] = spec.axis.interval
    const scale = scales.y.scale
    rows.forEach((row, i) => {
      const x = X(row), a = scale(row[low]), b = scale(row[high])
      const g = svg.append('g').attr('pointer-events', 'none').attr('stroke', '#3a617a').attr('stroke-width', 2)
      g.append('line').attr('x1', x).attr('x2', x).attr('y1', a).attr('y2', b)
        .attr('data-interval', primary.table + ':' + i)
      for (const y of [a, b]) g.append('line').attr('x1', x - 5).attr('x2', x + 5).attr('y1', y).attr('y2', y)
    })
  }
  function tooltip(r) {
    const lines = []
    const keys = new Set(['instant', 'gap', 'position', 'midpoint', 'colIndex', 'rowIndex', 'lower', 'upper', 'display_betweenness'])
    const titlesByField = {first: titles.x, second: titles.y, date: titles.x, label: titles.x,
      value: spec.shade ? 'Records' : titles.y, group: titles.color, n: 'Source rows', column: titles.x,
      row: titles.y, id: 'Endpoint', community: 'Group', component: 'Component', degree: 'Neighbors',
      weight: 'Strength', betweenness: 'Betweenness', source: titles.x, target: titles.y, rate: 'Proportion',
      successes: 'Successes', trials: 'Trials', low95: '95% lower', high95: '95% upper'}
    for (const [key, v] of Object.entries(r)) {
      if (keys.has(key) || (key === 'n' && titles.y === 'Records' && r.value === v)) continue
      const unit = key === 'first' ? titles.xUnit : key === 'value' || key === 'second' ? titles.unit : ''
      const value = titles.fraction && ['low95', 'high95', 'rate'].includes(key) ?
        format(v * 100, '%') : format(v, unit)
      lines.push(shorten(titlesByField[key] || key, 182) + '  ' + shorten(value, 330))
    }
    return lines.join('\n')
  }
  function boxFor(r) {
    let w = scales.x.band || 0, h = scales.y.band || 0
    let x = X(r), y = Y(r)
    if (spec.span === 'x') {
      const zero = scales.x.scale(0)
      w = Math.max(r[spec.x.field] === 0 ? 1.6 : .8, Math.abs(x - zero))
      x = (zero + x) / 2
      h = Math.min(h, compact ? 38 : 50)
    }
    if (spec.span === 'y') {
      const zero = scales.y.scale(0)
      h = Math.max(.8, Math.abs(y - zero))
      y = (zero + y) / 2
      if (spec.x.max) w = Math.max(1, scales.x.scale(r[spec.x.max]) - scales.x.scale(r[spec.x.min]) - 1.5)
    }
    return [x - w / 2, y - h / 2, w, h]
  }
  const centers = []
  const layers = []
  for (const layer of spec.marks.slice().reverse()) {
    const g = svg.append('g')
    tables[layer.table].forEach((r, i) => {
      const el = g.append(layer.tag)
      if (layer.tag === 'circle') {
        el.attr('cx', X(r)).attr('cy', Y(r)).attr('r', rad(r))
          .attr('fill', fill(r)).attr('fill-opacity', points ? .97 : .82)
          .attr('stroke', '#fff').attr('stroke-width', points ? 1.3 : .8)
      } else if (layer.tag === 'rect') {
        const [x, y, w, h] = boxFor(r)
        el.attr('x', x).attr('y', y).attr('width', w).attr('height', h).attr('fill', fill(r)).attr('rx', 1.5)
        if (spec.endValues && r[spec.x.field] === 0) el.attr('stroke', '#156c73').attr('stroke-width', 2)
        if (spec.inscribe && w > 40 && h > 20) {
          note(X(r), Y(r) + 4, format(r[spec.inscribe]), w, 'middle', true)
        }
      } else if (layer.tag === 'line') {
        const a = points.get(r[relation.source]), b = points.get(r[relation.target])
        el.attr('x1', a[0]).attr('x2', b[0]).attr('y1', a[1]).attr('y2', b[1])
          .attr('stroke', '#78949d').attr('stroke-width', 1.85).attr('stroke-opacity', .65)
      }
      if (spec.endValues && layer === primary) {
        note(width - 9, Y(r) + 4, format(r[spec.x.field], titles.unit, true), marginRight - 9, 'end', true)
      }
      mark(el.node(), layer.table, i, tooltip(r))
      if (layer === primary) centers.push([X(r), Y(r), i])
      layers.push({el, r, layer})
    })
  }
  // A card can request a few direct names for the ranked point selection.
  // Fit labels around existing marks without moving their measured coordinates.
  if (spec.directLabels) {
    const label = spec.directLabels, limit = compact ? label.compact : label.limit
    const ranked = centers.map(([x,y,i]) => [x,y,i,rows[i][label.by]])
      .sort((a,b) => (a[3] - b[3]) * (label.order === 'low' ? 1 : -1))
    const occupied = centers.map(([x,y,i]) => {
      const r = rad(rows[i]) + 3
      return [x-r, y-r, x+r, y+r]
    })
    for (const [x,y,i] of ranked.slice(0,limit)) {
      const line = note(0,0,rows[i][label.text],compact ? 80 : 135,'middle',true)
        .attr('data-direct-label',primary.table+':'+i)
        .attr('stroke','#fff').attr('stroke-width',3.5).attr('paint-order','stroke')
      const hw = line.node().getComputedTextLength()/2+3, hh = font*.65+2
      const dx = rad(rows[i])+hw+6, dy = rad(rows[i])+hh+6
      const offsets = [[0,-dy],[dx,0],[-dx,0],[0,dy],[dx,-dy],[-dx,-dy],[dx,dy],[-dx,dy]]
      const fits = offsets.find(([a,b]) => {
        const l=x+a-hw, r=x+a+hw, t=y+b-hh, end=y+b+hh
        return l>=3 && r<=width-3 && t>=header+1 && end<=height-26 &&
          occupied.every(box => r<box[0] || l>box[2] || end<box[1] || t>box[3])
      })
      if (!fits) { line.remove(); continue }
      const u = x+fits[0], v = y+fits[1]
      line.attr('x',u).attr('y',v+font*.34)
      occupied.push([u-hw,v-hh,u+hw,v+hh])
    }
  }
  if (points) {
    function emphasize(id) {
      const linked = new Set([id])
      for (const row of tables[relation.edges]) {
        if (row[relation.source] === id) linked.add(row[relation.target])
        if (row[relation.target] === id) linked.add(row[relation.source])
      }
      for (const item of layers) {
        const active = item.layer === primary ? linked.has(item.r[relation.key]) :
          item.r[relation.source] === id || item.r[relation.target] === id
        item.el.attr('opacity', id == null || active ? 1 : .16)
      }
    }
    for (const {el, r, layer} of layers) {
      if (layer === primary) el.on('pointerenter focus', () => emphasize(r[relation.key]))
        .on('pointerleave blur', () => emphasize(null))
    }
  }
  // A drag from the background selects enclosed primary centers, using the same
  // row indexes as pointer, touch and keyboard selection.
  if (centers.length > 1) {
    const brush = svg.append('rect').attr('pointer-events', 'none').attr('fill', teal)
      .attr('fill-opacity', .09).attr('stroke', teal).attr('stroke-dasharray', '4 3').attr('display', 'none')
    let anchor = null
    svg.on('pointerdown', function(e) {
      if (e.button !== 0 || e.pointerType === 'touch' || e.target.closest('[data-mark],[role="button"]')) return
      e.preventDefault()
      this.setPointerCapture(e.pointerId)
      anchor = d3.pointer(e, this)
    }).on('pointermove', function(e) {
      if (!anchor) return
      const [x, y] = d3.pointer(e, this)
      brush.attr('display', null).attr('x', Math.min(x, anchor[0])).attr('y', Math.min(y, anchor[1]))
        .attr('width', Math.abs(x - anchor[0])).attr('height', Math.abs(y - anchor[1]))
    }).on('pointerup', function(e) {
      if (!anchor) return
      const [x, y] = d3.pointer(e, this)
      const [a, b] = anchor
      anchor = null
      brush.attr('display', 'none')
      const hits = centers.filter(([u, v]) => (u - a) * (u - x) <= 0 && (v - b) * (v - y) <= 0)
      pick(primary.table, hits.map(hit => hit[2]))
    }).on('pointercancel', () => { anchor = null; brush.attr('display', 'none') })
  }
}
