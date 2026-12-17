import { measureMarks, verifyDesign } from './verify-design.mjs'
import { chromium } from 'playwright'
const bytes = []
for await (const b of process.stdin) bytes.push(b)
const input = Buffer.concat(bytes).toString('utf8')
const payload = input.startsWith('{') ? JSON.parse(input) : { html:input }
const { html, design } = payload
const errors = []
let browser
try {
  browser = await chromium.launch({
    headless: true,
    channel: process.env.SL_BROWSER || 'chrome',
    chromiumSandbox: true,
    args: ['--disable-background-networking'],
  })
  const page = await browser.newPage({ offline: true, viewport: { width: 900, height: 560 } })
  page.on('pageerror', (e) => {
    const line = Number(/about:srcdoc:(\d+):/.exec(e.stack)?.[1])
    const evidence = line ? html.split('\n')[line - 1]?.trim().slice(0, 125) : ''
    errors.push(e.message.slice(0, 150) + (evidence ? ' near ' + evidence : ''))
  })
  page.on('crash', () => console.error('browser crash'))
  await page.route('**/*', (route) =>
    route.request().url() === 'http://127.0.0.1/preview'
      ? route.fulfill({
          contentType: 'text/html',
          body: '<style>*{margin:0;border:0}</style><iframe sandbox="allow-scripts" width="900" height="560"></iframe>',
        })
      : route.abort(),
  )
  await page.goto('http://127.0.0.1/preview')
  await page.evaluate((html) => {
    window.events = []
    const iframe = document.querySelector('iframe')
    addEventListener('message', (e) => {
      if (e.source !== iframe.contentWindow || e.data?.token !== '') return
      events.push(e.data.kind)
      if (e.data.kind === 'ready') window.audit = e.data.payload
    })
    iframe.srcdoc = html
  }, html)
  await page
    .waitForFunction(() => events.includes('ready') || events.includes('error'), null, {
      timeout: 4000,
    })
    .catch(() => {})
  const frame = page.frames()[1]
  if (errors.length) throw Error(errors.join('; '))
  await page.waitForTimeout(680)
  const stats = await frame.evaluate(() => {
    let m = [...document.querySelectorAll('[data-mark]')],
      visible = 0,
      invalid = 0,
      clipped = 0,
      targets = [],
      byTable = {}
    for (const el of m) {
      const r = el.getBoundingClientRect(),
        k = el.dataset.mark.split(':')[0]
      byTable[k] = (byTable[k] || 0) + 1
      if (/NaN|undefined|Infinity/.test(el.getAttribute('d') || '')) invalid++
      if (
        (r.width || r.height) &&
        r.right > 0 &&
        r.bottom > 0 &&
        r.left < innerWidth &&
        r.top < innerHeight
      ) {
        visible++
        let x = r.x + r.width / 2,
          y = r.y + r.height / 2
        if (targets.length < 4 && document.elementFromPoint(x, y)?.closest('[data-mark]') === el)
          targets.push([x, y])
      }
    }
    for (let el of document.querySelectorAll('text')) {
      const r = el.getBoundingClientRect()
      if (r.x < -3 || r.y < -3 || r.right > innerWidth + 3 || r.bottom > innerHeight + 3) clipped++
    }
    return {
      marks: m.length,
      byTable,
      visible,
      invalid,
      clipped,
      targets,
      labels: document.querySelectorAll('text').length,
    }
  })
  if (design) {
    const audit = await page.evaluate(() => window.audit)
    const observed = await frame.evaluate(measureMarks, design.marks)
    stats.design = verifyDesign(payload, audit, observed)
  }
  const target = stats.targets[0]
  delete stats.targets
  if (target) {
    await page.mouse.move(32, 45)
    await page.mouse.move(target[0] + 0.25, target[1])
    await page.mouse.move(...target, { steps: 3 })
    stats.tooltip = await frame
      .locator('#tip')
      .waitFor({ state: 'visible', timeout: 900 })
      .then(
        () => true,
        () => false,
      )
    if (!stats.tooltip)
      stats.tip = await frame.locator('#tip').evaluate((e) => e.outerHTML.slice(0, 135))
    await page.mouse.click(...target)
    stats.select = await page
      .waitForFunction(() => events.includes('selection'), null, { timeout: 700 })
      .then(
        () => true,
        () => false,
      )
  }
  if (errors.length) throw Error(errors.join('; '))
  if (
    !stats.visible ||
    stats.invalid ||
    stats.clipped > Math.max(5, stats.labels * 0.25) ||
    stats.select !== true ||
    stats.tooltip !== true
  )
    throw Error('Check mark binding, geometry and labels: ' + JSON.stringify(stats))
  console.log(JSON.stringify(stats))
} catch (e) {
  console.log(JSON.stringify({ error: e.message.slice(0, 350) }))
} finally {
  await browser?.close()
}
