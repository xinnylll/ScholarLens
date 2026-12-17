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
    if (process.argv.includes('--with-pair')) {
      await p.locator('#paired').click()
      await p.getByRole('heading',{name:'Recalculating after one edit'}).waitFor()
      const docs=JSON.parse(readFileSync(join(base,'change/questions.json'),'utf8'))
      assert.equal(docs.length,6)
      assert.equal(docs[0].question,docs[4].question)
      assert.notEqual(docs[0].digest,docs[4].digest)
      assert.deepEqual(await p.locator('.numbers').allTextContents(),['180 → 250 (+70)','180 → 130 (-50)'])
      for(const [j,item] of [docs[0],docs[4]].entries()) {
        const outer=p.frameLocator('iframe').nth(j)
        const inside=outer.frameLocator('iframe')
        const dots=inside.locator('[data-mark]')
        await dots.first().waitFor({state:'attached'})
        assert.equal(await dots.count(),2)
        assert.equal(await outer.locator('header > p').textContent(),item.caption)
        assert.equal(hash('change/'+item.tag+'.html'),item.html)
        assert.equal(hash('change/'+item.tag+'.json'),item.record)
        assert.equal(hash('change/'+item.input+'/月度记录.csv'),item.digest)
        await p.locator('section').nth(j).scrollIntoViewIfNeeded()
        await dots.last().click()
        await inside.locator('[data-mark].sl-selected').first().waitFor({state:'attached'})
        if(name==='mobile') {
          await p.screenshot({path:'.local/gallery-checks/mobile-point-'+item.input+'.png',animations:'disabled'})
        }
        await dots.last().click()
        await inside.locator('[data-mark].sl-selected').first().waitFor({state:'detached'})
        await dots.first().focus()
        await p.keyboard.press('Enter')
        await inside.locator('[data-mark].sl-selected').first().waitFor({state:'attached'})
        await p.keyboard.press('Enter')
        await inside.locator('[data-mark].sl-selected').first().waitFor({state:'detached'})
      }
      await p.mouse.move(1,1)
      await p.locator('summary').click()
      await p.evaluate(()=>window.scrollTo(0,0))
      assert.equal(await p.locator('mark').textContent(),'120 → 0')
      assert.equal(await p.locator('table tr').count(),7)
      assert.equal(await p.evaluate(()=>document.body.scrollWidth>innerWidth+1),false)
      await p.screenshot({path:'.local/gallery-checks/'+name+'-rows.png',fullPage:name==='desktop',animations:'disabled'})
      await p.locator('summary').click()
      await p.evaluate(()=>window.scrollTo(0,0))
      await p.screenshot({path:'.local/gallery-checks/'+name+'-change.png',fullPage:name==='desktop',animations:'disabled'})
      await p.locator('header a').click()
      await p.locator('nav button').first().waitFor({state:'attached'})
      console.log(name,'One edit, both interactive figures, opposite changes, original downloads and input hashes passed.')
    }
    assert.deepEqual(errors,[])
    assert.deepEqual(outside,[])
    console.log(name, width+'x'+height, '10 local studies, counts, data digests, selection and input download passed.')
    await ctx.close()
  }
} finally { await browser.close() }
