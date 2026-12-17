// Re-open just the studied SVGs. Return DOM primitives only. No metric
// implementation or stored measurements enter the reference calculation.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from 'playwright'
import { openPreview, loadPreview } from '../scripts/inspect-frame.mjs'

const [study, target] = process.argv.slice(2)
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) =>
  !/auth|key|cookie|pass(word)?|token|endpoint|secret|provider|trace|debug/i.test(k)))

function primitives() {
  const chart = document.getElementById('chart')
  const bounds = (e) => {
    const r = e.getBoundingClientRect()
    return [r.left, r.top, r.right, r.bottom]
  }
  const visible = (e) => e.checkVisibility({opacityProperty: true, visibilityProperty: true})
  const roots = [...chart.querySelectorAll('svg')].filter(el=>!el.ownerSVGElement)
  const plot = el => roots.findIndex(root=>root.contains(el))
  const text = Array.from(chart.querySelectorAll('svg text, [data-label], [data-axis-note]'))
    .filter(e => visible(e) && e.textContent.trim()).map(el => {
      const matrix = el instanceof SVGGraphicsElement ? el.getScreenCTM() : null
      return {value:el.textContent.trim(), box:bounds(el), plot:plot(el),
        tick:!!el.closest('.tick,[data-tick]'),
        font:parseFloat(getComputedStyle(el).fontSize)*(matrix?Math.hypot(matrix.c,matrix.d):1)}
    }).filter(t=>t.box[0] < t.box[2] && t.box[1] < t.box[3])
  const labels = text.map(t=>t.box)
  const scroll = [...chart.querySelectorAll('*')].filter(el=>el instanceof HTMLElement &&
    visible(el) && el.clientWidth && /^(auto|scroll)$/.test(getComputedStyle(el).overflowX))
    .map(el=>el.scrollWidth-el.clientWidth).filter(n=>n>3)
  const marks = Array.from(chart.querySelectorAll('[data-mark]')).filter(visible).map(el => {
    const key = el.getAttribute('data-mark')
    if (['circle','ellipse','rect'].includes(el.localName)) return {key, bounds:bounds(el),plot:plot(el)}
    if (el.localName === 'g' && el.querySelector('circle,ellipse'))
      return {key,bounds:bounds(el.querySelector('circle,ellipse')),plot:plot(el)}
    if (!['path','line'].includes(el.localName)) throw Error('Unexpected SVG primitive')
    const style = getComputedStyle(el), m = el.getScreenCTM()
    if (style.stroke === 'none' || !Number(style.strokeOpacity)) throw Error('Hidden edge')
    const scale = Math.max(Math.hypot(m.a,m.b), Math.hypot(m.c,m.d))
    const length = el.getTotalLength()
    const n = Math.max(1, Math.ceil(length * scale / 2))
    if (n > 10000) throw Error('Excessive curve length')
    const points = Array.from({length:n+1}, (_, i) => {
      const p = el.getPointAtLength(length * i / n).matrixTransform(m)
      return [p.x, p.y]
    })
    return {key, points, width: parseFloat(style.strokeWidth) *
      (style.vectorEffect === 'non-scaling-stroke' ? 1 : scale)}
  })
  return {width: innerWidth, height: innerHeight, labels, marks, text,
    plots:roots.map(bounds), horizontal:Math.max(0,...scroll)}
}

const browser = await chromium.launch({
  channel: process.env.SL_BROWSER || 'chrome', chromiumSandbox: true,
  args: ['--disable-background-networking'], env,
})
try {
  for (const q of process.argv.slice(4).length ? process.argv.slice(4).map(Number) : [1, 2, 3]) {
    const html = readFileSync(join(study, 'q' + q + '.frame'), 'utf8')
    for (const [width, height] of [[900,560], [390,844], [1440,900]]) {
      const page = await openPreview(browser, {width, height})
      const errors = []
      page.on('pageerror', e => errors.push(e.name))
      const {frame} = await loadPreview(page, html)
      const scene = await frame.evaluate(primitives)
      assert.deepEqual(errors, [])
      assert.deepEqual([scene.width, scene.height], [width, height])
      writeFileSync(join(target, q + '-' + width + '.json'), JSON.stringify(scene))
      await page.close()
    }
  }
} finally {
  await browser.close()
}
