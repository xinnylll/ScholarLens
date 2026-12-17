// Exercise the local UI against three real scripted runs in an isolated history.
// Supplemental negative cases change only intercepted responses in this browser.
import assert from 'node:assert/strict'
import { execFileSync, spawn } from 'node:child_process'
import { once } from 'node:events'
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { chromium } from 'playwright'
import { ready } from './ui.mjs'

const read = (file) => JSON.parse(readFileSync(file, 'utf8'))
const home = '.local/intent'
const index = join(home, 'latest-mock.json')
if (!existsSync(index)) execFileSync(process.execPath, ['scripts/study.mjs', 'intent'], { stdio: 'inherit' })
const folder = join(home, read(index).directory)
const [q1, q2, q3] = [1, 2, 3].map(n => read(join(folder, 'q' + n + '.json')))
const original = read('evidence/gallery/bundle.json')
const output = process.env.SL_REVIEW_SHOTS || '.local/browser-proof/review'
mkdirSync(output, { recursive: true })
const port = '18772', url = 'http://127.0.0.1:' + port + '/'
const env = Object.fromEntries(Object.entries(process.env).filter(([k]) =>
  !/auth|key|cookie|pass(word)?|token|endpoint|secret|provider|trace|debug/i.test(k)))
const app = spawn('python', ['-X', 'utf8', '-m', 'tests.preview', '--port', port], {
  stdio: ['ignore', 'pipe', 'inherit'], env,
})
const errors = [], external = []
let browser
try {
  await Promise.race([
    once(app.stdout, 'data'),
    once(app, 'exit').then(() => { throw Error('Preview server failed to start') }),
  ])
  browser = await chromium.launch({ channel: process.env.SL_BROWSER || 'chrome', headless: true,
    chromiumSandbox: true, env })
  const p = await browser.newPage({ viewport: {width: 1440, height: 900} })
  p.setDefaultTimeout(8000)
  p.on('pageerror', e => errors.push(e.message))
  p.on('console', m => {
    if (['error','warning'].includes(m.type())) errors.push(m.type() + ' ' + m.text().slice(0, 160))
  })
  await p.route('**/*', r => {
    const u = new URL(r.request().url())
    if (!['http:', 'https:'].includes(u.protocol) || u.origin === new URL(url).origin) return r.continue()
    external.push(u.hostname)
    return r.abort()
  })
  const button = name => p.getByRole('button', {name, exact: true})
  const capture = async name => {
    assert.equal(await p.locator('vite-error-overlay, [data-nextjs-dialog], .webpack-error').count(), 0)
    assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth))
    assert(await p.locator('.drawerbody,.comparison,.metric-breakdown').evaluateAll(
      nodes => nodes.every(n => n.scrollWidth <= n.clientWidth + 1)))
    // The frame debounces viewport changes before redrawing. Wait for the
    // same post-resize state as the rest of the browser suite.
    await ready(p, await p.locator('iframe').count())
    await p.screenshot({path: join(output, name + '.png')})
    console.log('Captured', name)
  }
  const opened = async (study) => {
    await p.locator('h1').filter({hasText: study.title}).waitFor()
    await ready(p)
  }
  const open = async (study) => {
    // The two-pane view redraws asynchronously when returning to one figure.
    await ready(p)
    await button('History').click()
    const entry = p.locator('.version').filter({hasText: study.title}).filter({hasNotText: 'From ' + study.title}).first()
    if (study.mock) assert.match(await entry.innerText(), /Mock study/i)
    await entry.focus()
    await entry.press('Enter')
    await p.getByRole('dialog', {name:'History'}).waitFor({state:'hidden'})
    await opened(study)
  }
  const row = label => p.locator('#metric-breakdown tr').filter({
    has: p.getByRole('rowheader', {name: label, exact: true}),
  })
  const fields = label => row(label).locator('td').allTextContents()
  const stage = title => p.locator('.activity-stage').filter({
    has: p.locator('summary strong').filter({hasText: title}),
  })
  const toggle = async title => stage(title).locator(':scope > summary').press('Enter')
  const drawer = p.getByRole('dialog', {name: 'Activity'})
  const select = p.getByLabel('Measured viewport')
  const compare = async () => {
    await button('Compare').click()
    await ready(p, 2)
    await p.getByRole('region', {name: 'Compare saved metrics'}).waitFor()
  }
  await p.addInitScript(id => { if (window === window.top) localStorage.setItem('analysis', id) }, q3.id)
  await p.goto(url)
  assert.equal(p.url(), url)
  assert.equal(await p.title(), 'ScholarLens · Research workspace')
  await opened(q3)
  assert.equal(await p.locator('.scope').innerText(), 'Mock study')
  await button('Activity').click()
  assert.deepEqual(await drawer.locator('summary > span[lang="zh"]').allTextContents(),
    ['设计选择','计算','验证指标','修复'])
  assert.match(await drawer.innerText(), /3 scripted responses · 0 calls/)
  await capture('activity')
  await stage('Design choice').getByText('Considered options', {exact: false}).click()
  assert((await drawer.innerText()).includes(q3.design.options[1].rejection))
  await toggle('Design choice')
  await toggle('Computation')
  assert.match(await drawer.innerText(), /12 groups from people.community/)
  await toggle('Computation')
  await toggle('Repairs')
  assert.match(await drawer.innerText(), /No repairs requested/)
  await toggle('Repairs')
  await toggle('Verification')
  assert.equal(await select.locator('option').count(), 3)
  assert.match(await drawer.innerText(), /Equal-width ink vs reference/)
  await select.selectOption({label: '390 × 844'})
  assert((await drawer.innerText()).includes(q3.checks.views[1].network.edge_crossings.toLocaleString('en-US')))
  await capture('activity-metrics')
  await button('Close').click()
  await compare()
  const left = q2.checks.views[0].network, right = q3.checks.views[0].network
  const num = (x, digits=0) => x.toLocaleString('en-US',{maximumFractionDigits:digits})
  function expected(a,b,percent=false) {
    const scale = percent ? 100 : 1, unit = percent?'%':'', digits = percent?2:0
    const sign = b>a?'+':b<a?'−':''
    return [num(a*scale,digits)+unit,num(b*scale,digits)+unit,
      sign+num(Math.abs(b-a)*scale,digits)+(percent?' pp':'')]
  }
  const cross = expected(left.edge_crossings, right.edge_crossings)
  assert((await p.locator('.metric-highlights').innerText()).includes(cross[0]+' → '+cross[1]))
  await capture('comparison')
  await button('Metrics').press('Enter')
  await p.getByRole('table',{name: 'Saved metrics'}).waitFor()
  assert.deepEqual(await fields('Edge crossings'), cross)
  assert(left.node_edge_occlusion>right.node_edge_occlusion)
  assert.deepEqual(await fields('Node–edge occlusions'),expected(left.node_edge_occlusion,right.node_edge_occlusion))
  if (left.component && right.component) {
    assert.deepEqual(await fields('Largest component area'),expected(left.component.share,right.component.share,true))
    assert(left.component.share >= left.component.threshold)
  }
  assert.deepEqual(await fields('Ambiguous length'),expected(left.ambiguity,right.ambiguity,true))
  assert.deepEqual(await fields('Coverage · ties'), ['100%', '100%', '0 pp'])
  const ink = await p.locator('.ink-check').innerText()
  for(const key of ['ink_pixels','weighted_pixels'])
    assert(ink.includes(num(right[key]/left[key],3)+'×'))
  await capture('comparison-expanded')
  for (const v of q3.checks.views) {
    await select.selectOption({label: v.width + ' × ' + v.height})
    const a = q2.checks.views.find(x => x.width === v.width)
    const [left, right, difference] = await fields('Edge crossings')
    assert.equal(left, a.network.edge_crossings.toLocaleString('en-US'))
    assert.equal(right, v.network.edge_crossings.toLocaleString('en-US'))
    assert.equal(difference, expected(a.network.edge_crossings,v.network.edge_crossings)[2])
  }
  await select.selectOption({label: '390 × 844'})
  await p.setViewportSize({width:390,height:844})
  await ready(p,2)
  await capture('comparison-mobile')
  await button('Metrics').click()
  await button('Compare').click()
  await ready(p)
  await button('Activity').click()
  await capture('activity-mobile')
  await button('Close').click()
  await p.setViewportSize({width:1280,height:800})
  await open(q2)
  await button('Activity').click()
  await toggle('Computation')
  assert.match(await drawer.innerText(), /Seed 42 · 12 groups · Modularity 0\.5336/i)
  await button('Close').click()
  await compare()
  assert.match(await p.locator('.comparison-note').innerText(), /Different data/)
  await button('Metrics').click()
  assert.equal((await fields('Visible marks'))[2], '—')
  await button('Compare').click()
  await open(q1)
  await button('Activity').click()
  await toggle('Verification')
  assert.match(await drawer.innerText(), /Smoothed discrete values/)
  assert.match(await drawer.innerText(), /Unmarked truncated axis/)
  await button('Close').click()
  await open(original)
  await button('Activity').click()
  assert(await drawer.locator('summary .unrecorded').count() >= 3)
  await toggle('Verification')
  assert.match(await stage('Verification').innerText(), /未记录/)
  await drawer.getByText('Event log', {exact:false}).click()
  assert.match(await drawer.innerText(), /Planner/i)
  await button('Close').click()
  await compare()
  await button('Metrics').click()
  assert.deepEqual(await fields('Visible marks'), ['未记录','未记录','—'])
  await capture('legacy')
  await button('Compare').click()
  for (const [change, expected] of [
    [d => d.checks.metric_version++, /Different measurement settings/],
    [d => d.tables.people.reverse(), /Different data/],
    [d => d.checks.views[0].network.limits.grid_px++, /Different graph roles/],
    [d => d.checks.views[0].network.baseline_id = 'other', /Different reference version/],
  ]) {
    const modified = structuredClone(q3)
    change(modified)
    modified.history.push({role:'Reviewer', action:'Repair requested', detail:'Test repair', stage:'visual', seconds:1})
    await p.route(url + 'api/version/' + q3.id, r => r.fulfill({json:modified}), {times:1})
    await open(q3)
    await button('Activity').click()
    await toggle('Repairs')
    assert.match(await drawer.innerText(), /Target · visual/i)
    await button('Close').click()
    await compare()
    assert.match(await p.locator('.comparison-note').innerText(), expected)
    await button('Metrics').click()
    assert.equal((await fields('Edge crossings'))[2], '—')
    await button('Compare').click()
    console.log('Guard checked', String(expected))
  }
  if (process.argv.includes('--linked')) {
    // Also exercise a changed cohort in the application, starting from a
    // browser selection. The separate Python audit checks every resulting row.
    await p.setViewportSize({width:1560, height:980})
    await open(q2)
    await compare()
    const left = p.frameLocator('iframe').first()
    const marks = left.locator('[data-mark]')
    await left.locator('.sl-selected').first().waitFor()
    assert.equal(await marks.count(), q1.tables.annual.length)
    assert.equal(await left.locator('.sl-selected').count(), await marks.count())
    const index = Number((await marks.last().getAttribute('data-mark')).split(':').at(-1))
    await marks.last().click()
    await p.waitForFunction(id => localStorage.analysis !== id || !!document.querySelector('.warning'),
      q2.id, {timeout:36000})
    assert.equal(await p.locator('.warning').count(), 0)
    await ready(p, 2)
    const uid = await p.evaluate(() => localStorage.analysis)
    // Keep the original response bytes. JSON.stringify turns 0.0 into 0
    // and would break the server's ordered table fingerprint on replay.
    const response = await p.request.get(url + 'api/version/' + uid)
    assert.equal(response.status(), 200)
    const bytes = await response.body()
    const result = JSON.parse(bytes.toString('utf8'))
    assert.equal(result.linkedFrom, q2.id)
    assert.equal(result.parent, q1.id)
    assert.equal(result.calls, 0)
    assert.equal(result.tokens, 0)
    assert.equal(result.code, q2.code)
    assert.deepEqual(result.selection.annual, q2.selection.annual.filter(i => i !== index))
    assert.notEqual(q2.fingerprint, result.fingerprint)
    assert.deepEqual(result.queries, q2.queries)
    assert(result.history.some(e => e.measurement?.seed === 42))
    assert.equal(result.checks.views.length, 3)
    const years = result.selection.annual.map(i => q1.tables.annual[i].year)
    const target = '.local/replay-check'
    mkdirSync(target, {recursive:true})
    writeFileSync(join(target, 'q2.json'), bytes)
    writeFileSync(join(target, 'selected.json'), JSON.stringify(years))
    await capture('rerun')
    await button('Compare').click()
    await open(q3)
    await compare()
    const node = p.frameLocator('iframe').last().locator('circle[data-mark]').first()
    const key = await node.getAttribute('data-mark')
    await node.focus()
    await node.press('Enter')
    const selected = left.locator('.sl-selected').first()
    await selected.waitFor()
    assert.equal(await selected.getAttribute('data-mark'), key)
    await p.locator('.choice').click()
    await p.locator('.record').first().waitFor()
    const records = await p.locator('.record').count()
    const person = q3.tables.people[Number(key.split(':').at(-1))]
    assert.equal(records, person.papers)
    const ids = await p.locator('.record').evaluateAll(rows =>
      rows.map(row => row.querySelector('small').textContent.split('·').at(-1).trim()))
    assert.deepEqual(ids.sort(), JSON.parse(person.paper_ids).sort())
    await capture('linked-evidence')
    console.log('Edited years', years, 'zero calls', result.fingerprint, 'linked row', key, 'papers', records)
  }
  assert.deepEqual(external, [])
  assert.deepEqual(errors, [])
  console.log('Review UI passed on loopback. Activity groups, legacy gaps, keyboard, 3 viewports, real deltas, 4 mismatch guards, zero warnings or external requests.')
} finally {
  await browser?.close()
  app.kill()
}
