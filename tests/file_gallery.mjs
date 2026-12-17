// Exercise actual local files, with both the index and every nested figure offline.
import {chromium} from 'playwright'
import assert from 'node:assert/strict'
import {readFileSync, mkdirSync} from 'node:fs'
import {resolve, join} from 'node:path'
import {pathToFileURL} from 'node:url'
import {createHash} from 'node:crypto'

const base=resolve(process.argv[2])
const read=key=>JSON.parse(readFileSync(join(base,key+'.json'),'utf8'))
const audit=read('audit')
const review=read('review')
const page=pathToFileURL(join(base,'index.html')).href
const hash=path=>createHash('sha256').update(readFileSync(join(base,path))).digest('hex')
assert.equal(audit.length,10)
assert.equal(review.length,10)
const browser=await chromium.launch({channel:process.env.SL_BROWSER||'chrome',headless:true,chromiumSandbox:true})
try {
  for (const [name,width,height] of [['desktop',1440,900],['mobile',390,844]]) {
    const ctx=await browser.newContext({viewport:{width,height},offline:true})
    const p=await ctx.newPage()
    const errors=[], outside=[]
    p.setDefaultTimeout(8000)
    p.on('pageerror',e=>errors.push(e.message))
    p.on('console',m=>{ if(['warning','error'].includes(m.type())) errors.push(m.text().slice(0,130)) })
    p.on('request',r=>{ if (/^https?:/.test(r.url())) outside.push(true) })
    await p.goto(page)
    await p.locator('main').waitFor()
    assert.equal(await p.locator('nav button').count(),10)
    for (const [i,item] of review.entries()) {
      const proof=audit[i]
      assert.equal(proof.key,item.key)
      if (width>850) await p.locator('nav button').nth(i).click()
      else await p.locator('select').selectOption(item.key)
      await p.waitForFunction(label=>document.querySelector('iframe').title===label,item.label)
      const outer=p.frameLocator('iframe')
      const marks=outer.frameLocator('iframe').locator('[data-mark]')
      await outer.getByRole('heading',{name:item.title,exact:true}).waitFor()
      await marks.first().waitFor({state:'attached'})
      assert.equal(await marks.count(),proof.marks)
      assert.equal(await outer.locator('header > p').textContent(),item.caption)
      assert.equal(await p.locator('#raw').getAttribute('href'),'inputs/'+item.input)
      assert.equal(await p.locator('#record').getAttribute('href'),item.data)
      assert.equal(await p.locator('#expand').getAttribute('href'),item.html)
      assert.equal(hash('inputs/'+item.input),proof.digest)
      assert.equal(hash(item.data),proof.record)
      assert.equal(hash(item.html),proof.html)
      assert.equal(await p.evaluate(()=>document.body.scrollWidth>innerWidth+1),false)
      if (['penguins','climate','club','rates'].includes(item.key)) {
        mkdirSync('.local/gallery-checks',{recursive:true})
        await p.screenshot({path:'.local/gallery-checks/'+name+'-'+item.key+'.png',animations:'disabled'})
      }
      await marks.first().focus()
      await p.keyboard.press('Enter')
      const chosen=outer.frameLocator('iframe').locator('[data-mark].sl-selected')
      await chosen.first().waitFor({state:'attached'})
      await p.keyboard.press('Enter')
      await chosen.first().waitFor({state:'detached'})
    }
    const [download]=await Promise.all([p.waitForEvent('download'),p.locator('#raw').click()])
    assert.equal(download.suggestedFilename(),review.at(-1).input)
    assert.equal(createHash('sha256').update(readFileSync(await download.path())).digest('hex'),audit.at(-1).digest)
    assert.deepEqual(errors,[])
    assert.deepEqual(outside,[])
    console.log(name, width+'x'+height, '10 local studies, counts, data digests, selection and input download passed.')
    await ctx.close()
  }
} finally { await browser.close() }
