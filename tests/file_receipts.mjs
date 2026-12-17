// Actual Chrome file picker and sandbox, independent downloads and clean offline contexts.
import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { copyFileSync, readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import { button, capture, current, filesSession, output, upload, waitForFile } from './file_ui.mjs'
import { ready } from './ui.mjs'

const base = '.local/file-review'
const inputs = [
  ['penguins','penguins.csv','pairs'],
  ['climate','atmosphere.xlsx','series','Annual means'],
  ['club','club.json','connections'],
  ['rates','渠道统计.xlsx','rates','渠道统计'],
  ['durations','durations.csv','distribution'],
  ['margins','margins.json','compare'],
  ['orders','orders.tsv','crosstab'],
  ['legacy','readings.xls','series'],
  ['decline','decline.csv','series'],
]
const selected = process.argv.slice(2)
if (selected.some(name => !inputs.some(([id]) => name === id))) throw Error('Unknown input')
execFileSync('python',['-X','utf8','-m','tests.file_examples'],{stdio:'inherit'})

async function download(p, option, path) {
  await button(p, 'Export').click()
  const item = p.locator('.pop').getByText(option, {exact:true})
  await item.waitFor({state:'visible'})
  const [file] = await Promise.all([p.waitForEvent('download', {timeout:30000}), item.press('Enter')])
  await file.saveAs(path)
  await p.locator('.pop').waitFor({state:'detached'})
}

async function inspectOffline(browser, path, doc) {
  const ctx = await browser.newContext({ viewport: {width: 1000,height: 780}, offline:true })
  const p = await ctx.newPage()
  const errors = [], remote = []
  p.setDefaultTimeout(7000)
  p.on('pageerror', e => errors.push(e.message))
  p.on('request', r => { if (/^https?:/.test(r.url())) remote.push(true) })
  try {
    await p.goto(pathToFileURL(resolve(path)).href)
    const frame = p.frameLocator('iframe')
    assert.equal(await p.locator('h1').textContent(), doc.title)
    assert.equal(await p.locator('header > p').textContent(), doc.caption)
    await frame.locator('[data-mark]').first().waitFor({state:'attached'})
    const marks = frame.locator('[data-mark]')
    assert.equal(await marks.count(), doc.checks.marks)
    await marks.first().focus()
    await p.keyboard.press('Enter')
    await frame.locator('[data-mark].sl-selected').first().waitFor({state:'attached'})
    await p.keyboard.press('Enter')
    assert.equal(await frame.locator('.sl-selected').count(), 0)
    assert.deepEqual(errors, [])
    assert.deepEqual(remote, [])
  } finally { await ctx.close() }
}
async function collect(p, key, doc) {
  const first = doc.design.marks[0].table
  const frame = p.frames()[1]
  assert.equal(await frame.locator('[data-mark]').count(), doc.checks.marks)
  assert.equal(await p.locator('.answer > p').innerText(), doc.caption)
  await capture(p, key+'-review')
  copyFileSync(output+'/'+key+'-review.png', base+'/screens/'+key+'.png')
  const target = frame.locator('[data-mark="'+first+':0"]')
  await target.focus()
  await p.keyboard.press('Enter')
  await p.locator('.choice').click()
  const panel = p.getByRole('dialog')
  const links = doc.file.members[first][0]
  await panel.locator('.sourceTable tbody tr').first().waitFor()
  assert.equal(await panel.locator('tbody tr').count(), Math.min(20,links.length))
  const positions = await panel.locator('tbody td:first-child').allTextContents()
  assert.deepEqual(positions.map(v => Number(v.trim())), links.slice(0,20).map(i => doc.file.positions[i]))
  await p.keyboard.press('Escape')
  await p.locator('.footbar').getByText('Clear').click()
  const html = base+'/figures/'+key+'.html'
  const data = base+'/records/'+key+'.json'
  await download(p, 'Analysis record', data)
  const exported = JSON.parse(readFileSync(data, 'utf8'))
  assert.deepEqual(exported.file, doc.file)
  assert.equal(exported.fingerprint, doc.fingerprint)
  await download(p, 'Offline HTML', html)
  await inspectOffline(p.context().browser(), html, doc)
  console.log(key, doc.file.facts.used, 'rows', doc.design.selected, doc.checks.marks, 'marks, record and offline HTML passed')
  return {key, input:doc.file.name, data, html, title:doc.title, caption:doc.caption, facts:doc.file.facts}
}

const receipts = [], failures = []
for (const [index, [key, name, method, sheet]] of inputs.entries()) {
  if (selected.length && !selected.includes(key)) continue
  // Start a fresh server, browser profile and article history for each file.
  // A failing case cannot leak a previous selection or stop another file's proof.
  try {
    await filesSession(async p => {
      await ready(p)
      const result = await upload(p, base+'/inputs/'+name, {sheet})
      assert.equal(result.file.config.method, method, key)
      assert.equal(result.parent, null)
      assert.equal(result.file.name, name)
      if (sheet) assert.equal(result.file.sheet, sheet)
      receipts.push(await collect(p, key, result))
      if (key === 'penguins') {
        const before = await current(p)
        const input = p.getByRole('textbox', {name:'Ask a question'})
        await input.fill('按 species 比较 body_mass_g 的中位数')
        await input.press('Enter')
        const follow = await waitForFile(p, before)
        assert.equal(follow.file.config.method, 'compare')
        assert.equal(follow.file.config.y, 5)
        assert.equal(follow.file.config.stat, 'median')
        receipts.push(await collect(p, 'species', follow))
      }
    }, 18840 + index)
  } catch (error) {
    failures.push(key)
    console.error(key, error.message.slice(0,400))
  }
}
if (failures.length) throw Error('Failed files: ' + failures.join(', '))
if (!selected.length) {
  writeFileSync(base+'/review.json',JSON.stringify(receipts,null,2)+'\n')
  execFileSync('python',['-X','utf8','-m','tests.file_audit'],{stdio:'inherit'})
}
