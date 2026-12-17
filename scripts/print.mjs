// Export the local Option A artwork at exactly seven inches. No CDN or host fonts.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { mkdirSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { chromium } from 'playwright'

const python = process.env.PYTHON || 'python'
const env = Object.fromEntries(Object.entries(process.env).filter(([key]) =>
  !/token|secret|auth|cookie|endpoint|password|provider|key|debug|trace/i.test(key)))
const work = resolve('.local/figure-qa')
const folder = process.argv.includes('--check') ? work : resolve('docs/figures')
const base = join(folder, 'scholarlens-option-a')
mkdirSync(work, {recursive:true})
const source = (...args) => ['-X', 'utf8', 'scripts/architecture.py', ...args]
execFileSync(python, source(folder), {env})
const browser = await chromium.launch({
  channel: process.env.SL_BROWSER || 'chrome', headless:true, chromiumSandbox:true, env,
})
try {
  const page = await browser.newPage({
    viewport:{width:672, height:416}, deviceScaleFactor:3.125, offline:true,
  })
  const errors = []
  page.on('pageerror', e => errors.push(e.message))
  await page.goto(pathToFileURL(base + '.html').href)
  const geometry = await page.evaluate(async () => {
    await document.fonts.ready
    const root = document.querySelector('svg')
    const issues = []
    const labels = [...root.querySelectorAll('text')].map(t => {
      const b = t.getBBox()
      const x = b.x, y = b.y, right = x+b.width, bottom = y+b.height
      const font = Number(t.getAttribute('font-size'))
      const label = t.textContent
      if (font < 14 || x < 5 || y < 4 || right > 1003 || bottom > 620) issues.push('Outside page ' + label)
      if (t.dataset.max && b.width > Number(t.dataset.max))
        issues.push('Width ' + label + ' ' + b.width.toFixed(1) + ' > ' + t.dataset.max)
      const node = t.closest('[data-box]')
      if (node) {
        const [a,c,w,h] = node.dataset.box.split(' ').map(Number)
        if (x < a+2 || right > a+w-2 || y < c-1 || bottom > c+h+1) issues.push('Outside node ' + label)
      }
      return {x,y,right,bottom,font,label,baseline:Number(t.getAttribute('y'))}
    })
    for (const [i, a] of labels.entries()) {
      for (const b of labels.slice(i+1)) {
        if (Math.min(a.right,b.right)-Math.max(a.x,b.x)>0 &&
            Math.abs(a.baseline-b.baseline) < Math.min(a.font,b.font))
          issues.push('Label overlap ' + a.label + ' / ' + b.label)
      }
    }
    const boxes = [...root.querySelectorAll('[data-box]')].map(g => ({
      id:g.id, dims:g.dataset.box.split(' ').map(Number)
    }))
    const paths = [...root.querySelectorAll('path[data-route]')]
    const occupied = new Map()
    for (const el of paths) {
      const id = el.dataset.route, length = el.getTotalLength()
      for (let i=0;i<=length;i+=0.5) {
        const {x,y} = el.getPointAtLength(i)
        for (const {id:box,dims:[l,t,w,h]} of boxes)
          if (x>l+0.2 && x<l+w-0.2 && y>t+0.2 && y<t+h-0.2) issues.push(id + ' passes through ' + box)
        for (const a of labels)
          if (x>=a.x-1 && x<=a.right+1 && y>=a.baseline-a.font && y<=a.baseline+4)
            issues.push(id + ' touches ' + a.label)
        const key = Math.round(x) + '/' + Math.round(y)
        if (occupied.has(key) && occupied.get(key) !== id) issues.push(id + ' crosses ' + occupied.get(key))
        occupied.set(key,id)
      }
    }
    return {issues:[...new Set(issues)],nodes:boxes.length,labels:labels.length,routes:paths.length,
      minPt:Math.min(...labels.map(x=>x.font))/2, fonts:[...document.fonts].map(f=>f.family+' '+f.status),
      css:[root.clientWidth,root.clientHeight]}
  })
  writeFileSync(join(work, 'geometry.json'), JSON.stringify(geometry,null,2)+'\n')
  console.log(geometry)
  // Keep the diagnostic proof even if a layout guard rejects the publication files.
  if (geometry.issues.length || process.argv.includes('--check')) {
    await page.setViewportSize({width:1008,height:624})
    await page.screenshot({path:join(work, 'proof.png'), scale:'css'})
    await page.setViewportSize({width:672,height:416})
  }
  assert.deepEqual(geometry.css,[672,416])
  assert.deepEqual(geometry.fonts, Array(3).fill('SLFigure loaded'))
  assert.deepEqual(geometry.issues,[])
  assert.deepEqual(errors,[])
  const raster = await page.screenshot({type:'png'})
  const png = execFileSync(python,source('--density'),{env,input:raster,maxBuffer:4*1024**2})
  writeFileSync(base+'.png',png)
  const pdf = await page.pdf({preferCSSPageSize:true, printBackground:true,
    tagged:true,displayHeaderFooter:false})
  assert(pdf.includes('/FontFile2') && !pdf.includes('/Subtype /Type3'), 'Expected embedded TrueType')
  assert(!pdf.includes('/Subtype /Image'), 'Expected vector-only artwork')
  writeFileSync(base+'.pdf', pdf)
  console.log('Option A — 504 × 312 pt, 2100 × 1300 px with 300 dpi metadata')
} finally {
  await browser.close()
}
