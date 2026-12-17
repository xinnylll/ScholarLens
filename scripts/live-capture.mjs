// Capture already-verified, locally generated frames. The preview route has no network.
import { chromium } from 'playwright'
import { readFileSync, writeFileSync } from 'node:fs'
import { join,resolve } from 'node:path'
import { pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'
import { openPreview, loadPreview } from './inspect-frame.mjs'

const [location] = process.argv.slice(2)
const folder = resolve(location)
const path = name => join(folder,name)
const targets = JSON.parse(readFileSync(path('targets.json'), 'utf8'))
const browser = await chromium.launch({headless:true,channel:process.env.SL_BROWSER || 'chrome',
  chromiumSandbox:true,args:['--disable-background-networking']})
try {
  const page = await openPreview(browser,{width:1100,height:700})
  const {frame}=await loadPreview(page,readFileSync(path('frame.html'),'utf8'))
  const sample=frame.locator('[data-mark]').first()
  await sample.waitFor({state:'attached'})
  const capture=await frame.evaluate(()=>{
    const bounds=e=>{
      const b=e.getBoundingClientRect()
      return {x:b.left+b.width/2,y:b.top+b.height/2,top:b.top,bottom:b.bottom}
    }
    const all=selector=>[...document.querySelectorAll('#chart '+selector)]
    return {
      marks:all('[data-mark]').map(e=>({
        ref:e.getAttribute('data-mark'),tag:e.localName,label:e.getAttribute('aria-label'),
        ...bounds(e),fill:getComputedStyle(e).fill,r:getComputedStyle(e).r,
        stroke:getComputedStyle(e).stroke,strokeWidth:getComputedStyle(e).strokeWidth
      })),
      visibleText:document.querySelector('#chart').innerText,
      text:all('text').map(e=>e.textContent),
      labels:all('text').map(e=>({text:e.textContent,...bounds(e)})),
      intervals:all('[data-interval]').map(e=>({ref:e.getAttribute('data-interval'),...bounds(e)})),
      controls:[...document.querySelectorAll('button,input,select')].map(e=>e.getAttribute('aria-label')||e.textContent)
    }
  })
  await page.screenshot({path:path('figure.png')})
  capture.sequence=[]
  for (const [i,ref] of targets.entries()) {
    assert.match(ref,/^[a-zA-Z_]\w*:[0-9]+$/)
    const element=frame.locator('[data-mark="'+ref+'"]').first()
    await element.click({modifiers:i?['Shift']:[],timeout:5000})
    await page.waitForFunction(n=>events.filter(e=>e.kind==='selection').length>=n,i+1,{timeout:3000})
    const picked=await page.evaluate(()=>events.filter(e=>e.kind==='selection').at(-1).payload)
    assert.deepEqual(Object.entries(picked).flatMap(([k,v])=>v.map(j=>k+':'+j)).sort(),targets.slice(0,i+1).sort())
    capture.sequence.push(picked)
  }
  capture.selection=capture.sequence.at(-1) || {}
  if (targets.length) {
    await page.mouse.move(0,0)
    await page.screenshot({path:path('selection.png')})
  }
  const exported=await browser.newPage({offline:true,viewport:{width:1100,height:760}})
  const external=[]
  exported.on('request',r=>{if(/^https?:/.test(r.url()))external.push(r.method())})
  await exported.goto(pathToFileURL(path('interactive.html')).href)
  const child=exported.frameLocator('iframe')
  const observed=child.locator('[data-mark]')
  await observed.first().waitFor({state:'attached',timeout:5000})
  assert.deepEqual((await observed.evaluateAll(els=>els.map(e=>e.dataset.mark))).sort(),
    capture.marks.map(e=>e.ref).sort())
  await observed.first().focus()
  await exported.keyboard.press('Enter')
  await child.locator('.sl-selected').first().waitFor({state:'attached',timeout:5000})
  await exported.keyboard.press('Enter')
  assert.equal(await child.locator('.sl-selected').count(),0)
  assert.deepEqual(external,[])
  capture.offline_keyboard=true
  writeFileSync(path('display.json'),JSON.stringify(capture,null,2)+'\n')
  console.log('Live view capture',capture.marks.length,'marks,',targets.length,'actual shift/click targets. Offline export verified.')
} finally {
  await browser.close()
}
