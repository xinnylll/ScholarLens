import assert from 'node:assert/strict'
import {chromium} from 'playwright'
import {resolve} from 'node:path'
import {readFileSync} from 'node:fs'
import {createHash} from 'node:crypto'
import {button, capture, current, state, waitForFile} from './file_ui.mjs'

const samples = [
  ['club.json', 'connections', '0.4376'],
  ['渠道统计.xlsx', 'rates', '30 of 120', '渠道统计'],
  ['penguins.csv', 'pairs', '-0.2351'],
  ['readings.xls', 'series', 'increased by 10'],
  ['decline.csv', 'series', 'decreased by 7'],
  ['orders.tsv', 'crosstab', '9 observed combinations'],
]

export async function checkLocal(url,directory,channel='chrome',n=samples.length) {
  const origin=new URL(url).origin
  assert.match(url,/^http:\/\/127\.0\.0\.1:\d+\/\?upload=1$/)
  const browser=await chromium.launch({channel,chromiumSandbox:true,headless:true})
  try {
    const ctx=await browser.newContext({baseURL:origin, viewport:{width:1440,height:900}})
    const p=await ctx.newPage()
    p.setDefaultTimeout(10000)
    const errors=[], external=[]
    p.on('pageerror',e=>errors.push(e.message))
    p.on('console',m=>{if(['warning','error'].includes(m.type())) errors.push(m.text().slice(0,200))})
    await ctx.route('**/*', route=>{
      const u=new URL(route.request().url())
      if (['http:','https:'].includes(u.protocol) && u.origin!==origin) {
        external.push(u.hostname)
        return route.abort()
      }
      return route.continue()
    })
    await p.goto(url)
    const dialog=p.getByRole('dialog',{name:'Upload data'})
    await dialog.locator('input[type=file]').waitFor({state:'attached'})
    const before=await state(p)
    assert.equal(before.config.live,false)
    assert.equal(before.files.active.length,0)
    assert.equal(p.url(),origin+'/')
    await capture(p,channel+'-fresh')
    for(const [name,method,expected,sheet] of samples.slice(0,n)) {
      const previous=await current(p)
      const path=resolve(directory,name)
      await dialog.locator('input[type=file]').setInputFiles(path)
      if(sheet) await button(p,sheet).click()
      const doc=await waitForFile(p,previous)
      assert.equal(doc.file.digest,createHash('sha256').update(readFileSync(path)).digest('hex'))
      assert.equal(doc.file.config.method,method)
      assert(doc.caption.includes(expected),doc.caption)
      const marks=p.frameLocator('iframe').locator('[data-mark]')
      assert.equal(await marks.count(),doc.checks.marks)
      await marks.first().focus()
      await p.keyboard.press('Enter')
      await p.locator('.choice').waitFor()
      await capture(p,channel+'-launch-'+method)
      await button(p,'Upload data').click()
      await button(dialog,'Remove '+name).click()
      await button(dialog,'Remove file').click()
      await dialog.getByText('In this session').waitFor({state:'hidden'})
      const after=await state(p)
      assert.equal(after.files.active.length,0)
      assert.equal(after.runs.length,before.runs.length)
      assert.equal((await p.request.get('/api/version/'+doc.id)).status(),400)
      console.log(channel, name, doc.checks.marks, 'marks, caption, selection and removal passed.')
    }
    assert.deepEqual(errors,[])
    assert.deepEqual(external,[])
  } finally {await browser.close()}
}
