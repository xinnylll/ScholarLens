import { session, ready, selectExample, point, sleep } from './ui.mjs'
import { mkdirSync, writeFileSync, copyFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'
const root = '.local/movie/'
mkdirSync(root, { recursive: true })
const parts = {}
let p,
  key,
  i = 0,
  last = [800, 160]
async function snap(weight = 1) {
  const name = 'frame' + ++i + '.png'
  await p.screenshot({ path: root + name })
  parts[key].push([name, weight])
}
function part(name) {
  console.log(name)
  key = name
  parts[key] = []
}
function still(name, weight) {
  const file = name + '.png'
  copyFileSync('evidence/screens/' + file, root + file)
  parts[key].push([file, weight])
}
async function move(where, n = 5) {
  let xy = where
  if (!Array.isArray(where)) {
    await p.locator(where).first().scrollIntoViewIfNeeded()
    const b = await p.locator(where).first().boundingBox()
    xy = [b.x + b.width / 2, b.y + b.height / 2]
  }
  assert(xy)
  for (let j = 1; j <= n; j++) {
    const t = j / n,
      x = last[0] + (xy[0] - last[0]) * t,
      y = last[1] + (xy[1] - last[1]) * t
    await p.mouse.move(x, y)
    await p.evaluate(
      ([x, y]) => {
        let el = document.getElementById('demo-pointer')
        if (!el) {
          el = document.createElement('div')
          el.id = 'demo-pointer'
          el.style.cssText =
            'position:fixed;pointer-events:none;z-index:1000;display:block;width:22px;height:22px;border-radius:100%;background:#078e8033;border:2px solid #007e72;box-shadow:0 0 0 2px white'
          document.body.append(el)
        }
        el.style.left = x - 11 + 'px'
        el.style.top = y - 11 + 'px'
      },
      [x, y],
    )
    await snap(0.48)
  }
  last = xy
}
async function click(where, weight = 5) {
  await move(where)
  await p.mouse.click(...last)
  await sleep(250)
  if (weight) await snap(weight)
}
const frame = async (i = 0) => (await p.locator('iframe').nth(i).elementHandle()).contentFrame()
const m = (k, i) => '[data-mark="' + k + ':' + i + '"]'
async function study(i) {
  await click('.examples button:nth-of-type(' + (i + 1) + ')', 0)
  await ready(p)
  await snap(7)
}
async function toggle(n) {
  await click('.icontext', 0)
  await ready(p, n)
  await snap(6)
}
await session(async (page) => {
  p = page
  await ready(p)
  part('intro')
  await snap(9)
  await move(await point(await frame(), m('top_authors', 0)))
  await snap(10)
  part('source')
  await click('.source', 12)
  await p.locator('.drawerbody').evaluate((el) => el.scrollTo(0, 250))
  await snap(8)
  await p.keyboard.press('Escape')
  part('trend')
  await study(0)
  let f = await frame()
  await move(await point(f, m('collab_share', 1)))
  await snap(12)
  await click(await point(f, m('collab_share', 1)), 2)
  await p.keyboard.down('Shift')
  await click(await point(f, m('collab_share', 2)), 7)
  await p.keyboard.up('Shift')
  part('trace')
  await click('.trace', 9)
  await p.keyboard.press('Escape')
  await click('.footbar button:nth-last-child(2)', 11)
  await p.locator('.drawerbody').evaluate((el) => el.scrollTo(0, 410))
  await snap(7)
  await p.keyboard.press('Escape')
  part('force')
  await study(1)
  await move(await point(await frame(), m('top_authors', 0)))
  await snap(10)
  part('filter')
  await toggle(2)
  const left = await frame(0)
  await click(await point(left, m('collab_share', 5)), 3)
  await ready(p, 2)
  assert.match(await p.locator('.measures').innerText(), /101/)
  await snap(12)
  part('links')
  await toggle(1)
  await study(1)
  await click(await point(await frame(), m('coauthor_links', 2)), 6)
  await click('.choice', 12)
  assert.equal(await p.locator('a.record').count(), 16)
  await p.keyboard.press('Escape')
  part('detail')
  still('detail-ask', 4)
  still('detail-running', 3)
  still('detail-result', 8)
  part('reselect')
  still('detail-linked', 12)
  part('bundle')
  await study(2)
  f = await frame()
  let bb = await f.locator('input').boundingBox()
  await move([bb.x + bb.width * 0.85, bb.y + bb.height / 2])
  await p.mouse.down()
  await move([bb.x + 6, bb.y + bb.height / 2], 9)
  await snap(7)
  await move([bb.x + bb.width - 8, bb.y + bb.height / 2], 14)
  await p.mouse.up()
  await snap(8)
  part('compare')
  await toggle(2)
  await click(await point(await frame(), m('top_authors', 0)), 8)
  await move([225, 348])
  await snap(5)
  await click(await point(await frame(1), m('top_authors', 1)), 8)
  part('interpret')
  await move([918, 450])
  await snap(6)
  await move(await point(await frame(1), m('top_authors', 0)))
  await snap(12)
  part('matrix')
  still('matrix-ask', 4)
  still('matrix-running', 3)
  still('matrix-result', 9)
  part('topics')
  still('scope-ask', 4)
  still('scope-running', 2)
  still('scope-result', 9)
  part('end')
  await toggle(1)
  await click('.export .primary', 6)
  const download = p.waitForEvent('download')
  await click('.pop a', 0)
  const path = '.local/video-export.html'
  await (await download).saveAs(path)
  await p.context().setOffline(true)
  await p.goto(pathToFileURL(path).href)
  await sleep(500)
  await snap(6)
  f = await frame()
  await click(await point(f, m('top_authors', 0)), 8)
  await move([222, 540])
  await snap(5)
  writeFileSync(root + 'parts.json', JSON.stringify(parts))
}, 18784)

