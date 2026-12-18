import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { chromium } from 'playwright'
import { mkdirSync } from 'node:fs'
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
export async function session(act, port = 18767, module = 'tests.serve') {
  const app = spawn('python', ['-X', 'utf8', '-m', module, '--port', String(port)], {
    stdio: ['ignore', 'pipe', 'inherit'],
  })
  let b
  try {
    await Promise.race([
      once(app.stdout, 'data'),
      once(app, 'exit').then(() => {
        throw Error('Server exited')
      }),
    ])
    b = await chromium.launch({ channel: process.env.SL_BROWSER || 'chrome', headless: true })
    const context = await b.newContext({
      baseURL: 'http://127.0.0.1:' + port,
      viewport: { width: 1440, height: 900 },
      acceptDownloads: true,
    })
    const page = await context.newPage()
    page.setDefaultTimeout(9000)
    page.on('pageerror', (e) => console.error(e.message))
    await page.goto('http://127.0.0.1:' + port)
    await page.locator('header').waitFor()
    await act(page)
  } finally {
    await b?.close()
    app.kill()
  }
}
export async function ready(p, n = 1) {
  await p.waitForFunction(
    (n) =>
      document.querySelectorAll('iframe').length === n &&
      !document.querySelector('.loader,.running'),
    n,
    { timeout: 13000 },
  )
  await sleep(350)
  return p.frames().slice(1)
}
export async function selectExample(p, i) {
  // Legacy fixtures check their original paths and row labels byte-for-byte.
  await p.locator('.examples').waitFor()
  const archived = p.getByRole('button', {name:'Earlier recordings', exact:true})
  if (await archived.count()) await archived.click()
  const li = p.locator('.example').nth(i)
  await li.click()
  await li.and(p.locator('.active')).waitFor()
  return (await ready(p))[0]
}
export async function shot(p, name) {
  await sleep(250)
  mkdirSync('.local/shots', { recursive: true })
  await p.screenshot({ path: '.local/shots/' + name + '.png' })
}
export async function point(f, selector, idx = 0) {
  const offset = await (await f.frameElement()).boundingBox()
  const pt = await f.evaluate(
    ([s, i]) => {
      const el = document.querySelectorAll(s)[i]
      if (!el) return null
      let r = el.getBoundingClientRect()
      let tries = [
        [r.x + r.width / 2, r.y + r.height / 2],
        [r.x, r.y],
      ]
      for (const e of el.children) {
        const b = e.getBoundingClientRect()
        tries.push([b.x + b.width / 2, b.y + b.height / 2])
      }
      if (el.getTotalLength) {
        let m = el.getScreenCTM()
        for (let i of [
          0.5,
          0.36,
          0.7,
          0.16,
          0.8,
          0.26,
          0.61,
          ...Array.from({ length: 220 }, (_, j) => (j + 1) / 221),
        ]) {
          let v = el.getPointAtLength(el.getTotalLength() * i).matrixTransform(m)
          tries.push([v.x, v.y])
        }
      }
      return tries.find(([x, y]) => document.elementFromPoint(x, y)?.closest('[data-mark]') === el)
    },
    [selector, idx],
  )
  if (!pt) return null
  return [pt[0] + offset.x, pt[1] + offset.y]
}
export async function hover(p, f, s, i = 0) {
  const xy = await point(f, s, i)
  if (!xy) throw Error('No pointer target ' + s + ' ' + i)
  await p.mouse.move(xy[0] + 0.2, xy[1])
  await p.mouse.move(...xy, { steps: 3 })
  await f.locator('#tip').waitFor({ state: 'visible' })
  return xy
}
