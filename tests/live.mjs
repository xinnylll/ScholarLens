import { session, ready, selectExample, shot, hover, sleep } from './ui.mjs'
import { writeFileSync, mkdirSync, readFileSync, readdirSync, existsSync } from 'node:fs'
import { createHash } from 'node:crypto'
import assert from 'node:assert/strict'
const digest = () =>
  Object.fromEntries(
    ['engine', 'src', 'scripts'].flatMap((dir) =>
      readdirSync(dir)
        .filter((n) => /\.(py|tsx|ts|css|mjs)$/.test(n))
        .sort()
        .map((n) => [
          dir + '/' + n,
          createHash('sha256')
            .update(readFileSync(dir + '/' + n))
            .digest('hex'),
        ]),
    ),
  )
const dir = process.env.SL_EVAL || '.local/live-' + Date.now()
mkdirSync(dir, { recursive: true })
const before = digest()
writeFileSync(dir + '/frozen.json', JSON.stringify(before, null, 2))
const tasks = [
  [
    'detail',
    'For the link I selected, which papers support it? Show their titles, IDs, and years in a table and plot counts of these shared papers by year in an interactive bar chart. Let me select years.',
  ],
  [
    'matrix',
    'Use exactly these same authors, links, and weights. Make a symmetric adjacency matrix sorted by primary institution then author name. Draw one cell on each side of the diagonal for each tie, color by weight, and let me select cells. Show short row labels and a weight key.',
  ],
  [
    'scope',
    'Start from all papers in 2024 with at least 5 authors. Show a horizontal bar chart of the five primary topics with the most papers, excluding missing topics. Include the paper count and mean citation count for each in tooltips.',
  ],
]
await session(async (p) => {
  const start = await (await p.request.get('/api/start')).json()
  assert(start.config.live)
  for (const [name, q] of tasks) {
    if (process.argv[2] && name !== process.argv[2]) continue
    if (existsSync(dir + '/' + name + '.json')) continue
    try {
      const f = await selectExample(p, name === 'detail' ? 1 : 2)
      if (name === 'detail') {
        let xy = await hover(p, f, '[data-mark="coauthor_links:2"]')
        await p.mouse.click(...xy)
        await p.locator('.choice').waitFor()
        await p.locator('.choice').click()
        await p.locator('.record').first().waitFor()
        assert.equal(await p.locator('.record').count(), 16)
        await shot(p, 'support')
        await p.keyboard.press('Escape')
      }
      if (name === 'scope') await p.locator('.sidehead button').click()
      await p.locator('textarea').fill(q)
      await shot(p, name + '-ask')
      await p.locator('.send').click()
      await p.locator('.running').waitFor()
      await sleep(2300)
      await shot(p, name + '-running')
      await p.locator('.running').waitFor({ state: 'hidden', timeout: 420000 })
      await sleep(600)
      if (await p.locator('.warning').count()) throw Error(await p.locator('.warning').innerText())
      const id = await p.evaluate(() => localStorage.analysis)
      const doc = await (await p.request.get('/api/version/' + id)).json()
      assert.equal(doc.question, q)
      writeFileSync(dir + '/' + name + '.json', JSON.stringify(doc))
      console.log(
        name,
        doc.id,
        doc.fingerprint,
        doc.checks,
        doc.history.map((x) => x.action),
      )
      await ready(p)
      await shot(p, name + '-result')
      if (name === 'detail') {
        await p.locator('.icontext').click()
        await ready(p, 2)
        const source = await p.locator('iframe').first().elementHandle()
        const left = await source.contentFrame()
        const xy = await hover(p, left, '[data-mark="coauthor_links:3"]')
        await p.mouse.click(...xy)
        await p.locator('.running').waitFor()
        await p.locator('.running').waitFor({ state: 'hidden', timeout: 35000 })
        await ready(p, 2)
        await shot(p, 'detail-linked')
        const id = await p.evaluate(() => localStorage.analysis)
        const next = await (await p.request.get('/api/version/' + id)).json()
        assert.equal(next.linkedFrom, doc.id)
        writeFileSync(dir + '/linked.json', JSON.stringify(next))
        console.log('linked', next.id, next.selection)
        await p.locator('.icontext').click()
      }
    } catch (e) {
      console.error(name, e.message)
      process.exitCode = 1
      await shot(p, name + '-failure')
      await p.reload()
      await p.locator('header').waitFor()
    }
  }
  assert.deepEqual(digest(), before)
}, 18771)
