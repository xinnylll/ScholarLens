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
  const labels = Array.from(chart.querySelectorAll('svg text, [data-label], [data-axis-note]'))
    .filter(e => visible(e) && e.textContent.trim()).map(bounds)
  const marks = Array.from(chart.querySelectorAll('[data-mark]')).filter(visible).map(el => {
    const key = el.getAttribute('data-mark')
    if (el.localName === 'circle') return {key, bounds: bounds(el)}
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
  return {width: innerWidth, height: innerHeight, labels, marks}
}

const browser = await chromium.launch({
  channel: process.env.SL_BROWSER || 'chrome', chromiumSandbox: true,
  args: ['--disable-background-networking'], env,
})
try {
  for (const q of [1, 2, 3]) {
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
