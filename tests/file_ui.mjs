import assert from 'node:assert/strict'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { ready, session } from './ui.mjs'

export const button = (p, name) => p.getByRole('button', { name, exact: true })
export const output = '.local/file-browser'
export const state = async (p) => p.context().request.get('/api/start').then(r => r.json())
export const current = async (p) => p.evaluate(() => localStorage.getItem('analysis'))
export async function study(p) {
  const key = await current(p)
  assert(key?.startsWith('file-'))
  const response = await p.context().request.get('/api/version/' + key)
  assert(response.ok())
  const doc = await response.json()
  assert.equal(doc.calls, 0)
  assert.equal(doc.tokens, 0)
  assert.equal(doc.checks.views.length, 3)
  assert(doc.checks.views.every(v => v.select && v.tooltip && v.keyboard_select))
  assert(doc.checks.views.every(v => v.bindings.every(b => b.coverage === 1)))
  assert.equal(await p.locator('.title h1').innerText(), doc.title)
  return doc
}
export async function waitForFile(p, previous = '') {
  await p.waitForFunction(key =>
    (localStorage.getItem('analysis')?.startsWith('file-') && localStorage.getItem('analysis') !== key) ||
    !!document.querySelector('[role=alert]'), previous, {timeout:75000})
  assert.equal(await p.locator('[role=alert]').count(), 0, (await p.locator('[role=alert]').allTextContents()).join(' '))
  const [frame] = await ready(p)
  await frame.locator('[data-mark]').first().waitFor({state:'attached'})
  return study(p)
}
export async function capture(p, name) {
  assert.equal(await p.locator('vite-error-overlay, .webpack-error, [role=alert]').count(), 0)
  const result = await p.evaluate(async () => {
    await document.fonts.ready
    return {
      overflow: Math.max(0, document.documentElement.scrollWidth - innerWidth,
        document.querySelector('header').scrollWidth - innerWidth),
      text: document.body.innerText.trim().length,
    }
  })
  assert(result.text > 70 && result.overflow < 2, JSON.stringify(result))
  await p.screenshot({path:join(output, name+'.png'), animations:'disabled'})
}
export async function upload(p, path, {question, sheet, before}={}) {
  const key = await current(p)
  await button(p, 'Upload data').click()
  if (question) await p.locator('.fileLabel input').fill(question)
  if (before) await before(p)
  await p.locator('input[type=file]').setInputFiles(path)
  if (sheet != null) await button(p, sheet).click()
  return waitForFile(p, key)
}
export async function save(p, option, name) {
  await button(p, 'Export').click()
  const pending = p.waitForEvent('download')
  await p.locator('.pop').getByText(option, {exact:true}).click()
  const download = await pending
  const path = join(output, name)
  await download.saveAs(path)
  await p.keyboard.press('Escape')
  return readFileSync(path)
}

export async function filesSession(test, port) {
  mkdirSync(output, { recursive:true })
  await session(async p => {
    const errors = [], external = [], paper = []
    p.on('pageerror', e => errors.push(e.message))
    p.on('console', m => {
      if (['warning','error'].includes(m.type())) errors.push(m.type()+' '+m.text().slice(0,160))
    })
    await p.context().route('**/*', route => {
      const url = new URL(route.request().url())
      if (url.pathname === '/api/papers') paper.push(true)
      if (!['http:','https:'].includes(url.protocol) || url.origin === 'http://127.0.0.1:'+port) return route.continue()
      external.push(url.hostname)
      return route.abort()
    })
    try {
      await test(p)
      assert.deepEqual(external, [])
      assert.deepEqual(paper, [])
      assert.deepEqual(errors, [])
    } catch (e) {
      await p.screenshot({path:join(output, 'failure.png')}).catch(() => {})
      console.log('Browser diagnostics', errors.slice(0,4), external.length, paper.length)
      throw e
    }
  }, port)
}
