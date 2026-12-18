import { session, ready, selectExample, point, hover, sleep, shot } from './ui.mjs'
import { readFileSync, mkdirSync, copyFileSync } from 'node:fs'
import { pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'
import * as d3 from 'd3'
const proof = '.local/browser-proof'
mkdirSync(proof, { recursive: true })
async function save(p, n) {
  await shot(p, n)
  copyFileSync('.local/shots/' + n + '.png', proof + '/' + n + '.png')
}
const mark = (k, i) => '[data-mark="' + k + ':' + i + '"]'
const author = (i) => mark('top_authors', i),
  edge = (i) => mark('coauthor_links', i),
  year = (i) => mark('collab_share', i)
const fr = async (p, i) => (await p.locator('iframe').nth(i).elementHandle()).contentFrame()
const button = (p, name) => p.getByRole('button', { name, exact: true })
const choose = async (p, f, q) => {
  let pt = await hover(p, f, q)
  await p.mouse.click(...pt)
  await sleep(180)
}
const inspect = async (p, n) => {
  await button(p, n).click()
  await p.getByRole('dialog').waitFor()
  await save(p, n)
  await p.keyboard.press('Escape')
}
const d = JSON.parse(readFileSync('evidence/gallery/bundle.json'))
const { top_authors: authors, coauthor_links: links } = d.tables
async function checkHierarchy(f) {
  const [w, h] = await f.evaluate(() => [innerWidth, innerHeight])
  const institutions = [...new Set(authors.map((a) => a.primary_institution))].sort()
  const root = d3.hierarchy({
    children: institutions.map((v) => ({
      children: authors.filter((x) => x.primary_institution === v),
    })),
  })
  d3.cluster().size([Math.PI * 2, Math.min(w, h) / 2 - 60])(root)
  const points = new Map(root.leaves().map((n) => [n.data.author_id, n]))
  const line = d3
    .lineRadial()
    .angle((d) => d.x)
    .radius((d) => d.y)
    .curve(d3.curveBundle.beta(0.85))
  const actual = await f
    .locator('path[data-mark]')
    .evaluateAll((a) => Object.fromEntries(a.map((e) => [e.dataset.mark, e.getAttribute('d')])))
  const sizes = {}
  for (const [i, l] of links.entries()) {
    const path = points.get(l.source_id).path(points.get(l.target_id))
    sizes[path.length] = (sizes[path.length] || 0) + 1
    // This generated renderer repeats the shared ancestor as a control point.
    path.splice(path.length >> 1, 0, path[path.length >> 1])
    assert.equal(actual['coauthor_links:' + i], line(path))
  }
  assert.deepEqual(sizes, { 3: 10, 5: 94 })
  console.log('Matched 104 SVG paths against independent D3 node.path reference', sizes)
}
async function colors(f) {
  return f
    .locator('circle[data-mark]')
    .evaluateAll((els) =>
      Object.fromEntries(els.map((e) => [e.dataset.mark, e.getAttribute('fill')])),
    )
}
await session(async (p) => {
  let f = await selectExample(p, 0)
  await hover(p, f, year(1))
  await save(p, 'trend')
  assert.match(await f.locator('#tip').innerText(), /277/)
  await choose(p, f, year(1))
  await p.keyboard.down('Shift')
  await choose(p, f, year(2))
  await p.keyboard.up('Shift')
  assert.equal(await f.locator('.sl-selected').count(), 2)
  await save(p, 'years-picked')
  await button(p, 'Clear selection').click()
  await sleep(100)
  assert.equal(await f.locator('.sl-selected').count(), 0)
  await button(p, 'Filter').click()
  const filter = p.getByRole('searchbox', { name:'Filter rows' })
  await filter.fill('2021')
  await button(p, 'Highlight matches (1)').click()
  await f.locator(year(2)+'.sl-selected').waitFor()
  assert.equal(await p.locator('.linkedRows tr[aria-selected=true]').getAttribute('data-index'), '2')
  await ready(p) // row filtering changes canvas height, then the host redraws
  // The group's midpoint is the exact edge of its transparent hit circle.
  await f.locator(year(3)+' circle').first().click()
  await p.locator('.linkedRows tr[data-index="3"][aria-selected=true]').waitFor()
  assert.equal(await filter.inputValue(), '')
  await save(p, 'local-rows')
  await button(p, 'Filter').click()
  await button(p, 'Clear selection').click()
  await inspect(p, 'Data')
  await inspect(p, 'Code')
  await inspect(p, 'Activity')
  console.log('Annual tooltip, additive selection, clear and inspection panels passed')
  f = await selectExample(p, 1)
  await save(p, 'network')
  await hover(p, f, author(0))
  const neighbors = links.filter((e) =>
    [e.source_id, e.target_id].includes(authors[0].author_id),
  ).length
  assert.equal(
    await f
      .locator('circle[data-mark]')
      .evaluateAll((a) => a.filter((x) => +getComputedStyle(x).opacity === 1).length),
    neighbors + 1,
  )
  await save(p, 'neighbors')
  await choose(p, f, edge(2))
  await p.locator('.choice').click()
  await p.locator('.record').first().waitFor()
  assert.equal(await p.locator('.record').count(), 16)
  await save(p, 'papers')
  await p.keyboard.press('Escape')
  await p.locator('.icontext').click()
  await ready(p, 2)
  const left = await fr(p, 0)
  await choose(p, left, year(5))
  await p.locator('.running').waitFor({ state: 'hidden', timeout: 30000 })
  await ready(p, 2)
  if (await p.locator('.warning').count()) throw Error(await p.locator('.warning').innerText())
  const id = await p.evaluate(() => localStorage.analysis)
  const updated = await (await p.request.get('/api/version/' + id)).json()
  assert.deepEqual(updated.selection, { collab_share: [0, 1, 2, 3, 4] })
  assert.equal(updated.calls, 0)
  assert.notEqual(updated.fingerprint, d.fingerprint)
  await save(p, 'filtered')
  const baseline = JSON.parse(readFileSync('evidence/gallery/network.json'))
  assert(updated.tables.top_authors[0].paper_count < baseline.tables.top_authors[0].paper_count)
  console.log(
    'New year selection reran SQL with zero model calls',
    updated.fingerprint,
    updated.checks,
  )
  await p.locator('.icontext').click()
  await button(p, 'Previous analysis').click()
  await ready(p)
  await p.reload()
  await ready(p)
  assert.equal(
    await p
      .locator('.example.active')
      .innerText()
      .then((x) => x.trim().slice(0, 1)),
    '1',
  )
  f = await selectExample(p, 2)
  await checkHierarchy(f)
  await save(p, 'bundle')
  await button(p, 'Data').click()
  await p.locator('.tabs button').nth(1).click()
  await button(p, 'Select row 3').click()
  await f.locator(edge(2) + '.sl-selected').waitFor()
  await button(p, 'Clear selection').click()
  console.log('Underlying row selection locates a dense, overlapping relationship')
  const initial = await f.locator(edge(2)).getAttribute('d')
  const slider = f.locator('input')
  await slider.press('Home')
  await sleep(180)
  assert.notEqual(await f.locator(edge(2)).getAttribute('d'), initial)
  await save(p, 'unbundled')
  await button(p, 'Reset view').click()
  await ready(p)
  f = await fr(p, 0)
  assert.equal(await f.locator(edge(2)).getAttribute('d'), initial)
  await p.locator('.icontext').click()
  await ready(p, 2)
  const a = await fr(p, 0),
    b = await fr(p, 1)
  assert.deepEqual(await colors(a), await colors(b))
  await checkHierarchy(b)
  await choose(p, a, author(0))
  await b.locator(author(0) + '.sl-selected').waitFor()
  await p.mouse.move(120, 380, { steps: 6 })
  await save(p, 'compare')
  let item = 3
  while (item < 104 && !(await point(b, edge(item)))) item++
  assert(item < 104)
  await choose(p, b, edge(item))
  await a.locator(edge(item) + '.sl-selected').waitFor()
  await save(p, 'linked-pair')
  const width = p.getByRole('slider', { name:'Left chart width' })
  await width.press('Home')
  await p.waitForFunction(()=>document.querySelector('iframe').getBoundingClientRect().width<innerWidth*0.36)
  await button(p, 'Filter').click()
  await p.locator('.linkedRows tr[aria-selected=true][data-index="'+item+'"]').waitFor()
  assert.equal(await p.getByRole('combobox',{name:'Result table'}).inputValue(), 'coauthor_links')
  await button(p, 'Filter').click()
  await button(p, 'Reset view').click()
  await ready(p, 2)
  assert.equal(await width.inputValue(), '50')
  console.log(
    'Same colors, hover neighbors, slider geometry, reset, bidirectional selection, back and refresh passed',
  )
  await p.locator('.icontext').click()
  await ready(p)
  await button(p, 'Export').click()
  await save(p, 'export')
  const download = p.waitForEvent('download')
  await p.getByText('Offline HTML').click()
  const file = '.local/export.html'
  await (await download).saveAs(file)
  const offline = await p.context().newPage()
  await p.context().setOffline(true)
  await offline.goto(pathToFileURL(file).href)
  const of = await fr(offline, 0)
  await of.locator('input').waitFor()
  await choose(offline, of, author(0))
  assert.equal(await of.locator('.sl-selected').count(), 1)
  await of.locator('input').press('Home')
  await save(offline, 'offline')
  await offline.close()
  await p.context().setOffline(false)
  await button(p, 'History').click()
  assert(await p.locator('.version').count()>=7)
  await p.locator('.version').filter({hasText:'Symmetric Coauthor Adjacency Matrix'}).first().click()
  await ready(p)
  const matrix=await fr(p,0)
  await matrix.locator('[data-mark]').first().click()
  await sleep(200)
  assert.equal(await matrix.locator('.sl-selected').count(),2)
  console.log('History reopens additional runs, matrix selection works in app')
  await selectExample(p,2)
  await p.setViewportSize({ width: 390, height: 844 })
  await sleep(500)
  await save(p, 'mobile')
  await button(p,'Filter').click()
  await filter.fill('test')
  await save(p,'local-rows-mobile')
  assert(await p.evaluate(()=>document.querySelector('.linkedRows').getBoundingClientRect().right<=innerWidth))
  await button(p,'Filter').click()
  assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth))
  await button(p, 'Conversation').click()
  await p.locator('textarea').waitFor()
  console.log(
    'Offline download reopened and operated with networking disabled. Mobile layout and conversation passed.',
  )
})

await import('./design_checks.mjs')
await import('./ast.mjs')
await import('./worker-parity.mjs')
await import('./libraries.mjs')
await import('./metric-math.mjs')
await import('./metric-fixtures.mjs')
await import('./component-area.mjs')
await import('./surface.mjs')
await import('./review-ui.mjs')
await import('./workbench.mjs')
