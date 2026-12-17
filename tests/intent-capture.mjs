import { readFileSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'
import { pathToFileURL } from 'node:url'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { openPreview, loadPreview } from '../scripts/inspect-frame.mjs'

const [folder,q]=process.argv.slice(2)
const path=ext=>join(folder,'q'+q+'.'+ext)
const browser=await chromium.launch({headless:true,channel:process.env.SL_BROWSER||'chrome',
  chromiumSandbox:true,args:['--disable-background-networking']})
try {
  const page=await openPreview(browser,{width:1040,height:660})
  const {frame}=await loadPreview(page,readFileSync(path('frame'),'utf8'))
  await page.screenshot({path:path('png')})
  const capture=await frame.evaluate(()=>{
    const marks=Array.from(document.querySelectorAll('[data-mark]'),e=>({
      bind:e.dataset.mark,tag:e.localName,label:e.getAttribute('aria-label'),
      radius:e.localName==='circle'?+e.getAttribute('r'):null,
      width:['line','path'].includes(e.localName)?parseFloat(getComputedStyle(e).strokeWidth):null,
      y:e.localName==='circle'?+e.getAttribute('cy'):null,fill:getComputedStyle(e).fill
    }))
    const text=[...document.querySelectorAll('#chart svg text')].map(e=>[e.dataset.audit,e.textContent])
    const ranges=Array.from(document.querySelectorAll('[data-interval]'),el=>({
      id:el.dataset.interval,high:+el.getAttribute('y1'),low:+el.getAttribute('y2')}))
    const ticks=Array.from(document.querySelectorAll('.tick'),el=>({
      pct:parseFloat(el.textContent),y:+el.getAttribute('y')-4}))
    return {marks,text,ranges,ticks,controls:[...document.querySelectorAll('input')].map(e=>({
      name:e.getAttribute('aria-label'),value:e.value,min:e.min,max:e.max,step:e.step
    }))}
  })
  const sequence=[]
  if(q==='1'){
    const points=frame.locator('[data-mark]')
    const count=await points.count()
    // Select every displayed observation in reading order. Discover indices
    // from actual host events. No literal years or row IDs enter the SQL.
    for(let j=0;j<count;j++){
      await points.nth(j).click({modifiers:j?['Shift']:[]})
      await page.waitForFunction(n=>events.filter(e=>e.kind==='selection').length===n,j+1)
      sequence.push(await page.evaluate(()=>events.filter(e=>e.kind==='selection').at(-1).payload))
    }
    assert.equal(Object.values(sequence.at(-1)).flat().length,count)
  }
  if(q==='3'){
    const slider=frame.getByRole('slider')
    const paths=()=>frame.locator('path[data-mark]').evaluateAll(nodes=>nodes.map(e=>[e.dataset.mark,e.getAttribute('d')]))
    const initial=await paths()
    await slider.focus()
    await slider.press('Home')
    const straight=await paths()
    assert.deepEqual(straight.map(r=>r[0]),initial.map(r=>r[0]))
    assert.notDeepEqual(straight,initial)
    await slider.evaluate((e,value)=>{e.value=value;e.dispatchEvent(new Event('input'))},capture.controls[0].value)
    assert.deepEqual(await paths(),initial)
    capture.slider_reversible=true
    capture.pairs=[]
    for(const el of await frame.locator('[data-pair]').all()) {
      const label=await el.getAttribute('aria-label')
      await el.click()
      await page.waitForFunction(n=>events.filter(e=>e.kind==='selection').length===n,capture.pairs.length+1)
      capture.pairs.push({label,selection:await page.evaluate(()=>events.at(-1).payload)})
    }
  }
  capture.sequence=sequence
  capture.selection=sequence.at(-1)??{}
  // Open the actual portable HTML in a second, offline context.
  const portable=await browser.newPage({offline:true,viewport:{width:1040,height:720}})
  await portable.goto(pathToFileURL(path('html')).href)
  const child=portable.frames()[1]
  await child.locator('[data-mark]').first().waitFor({state:'visible'})
  assert.deepEqual(await child.locator('[data-mark]').evaluateAll(els=>els.map(e=>e.dataset.mark)),
    capture.marks.map(m=>m.bind))
  await child.locator('circle[data-mark]').first().focus()
  await portable.keyboard.press('Enter')
  assert.equal(await child.locator('.sl-selected').count(),1)
  capture.offline_keyboard=true
  writeFileSync(path('display.json'),JSON.stringify(capture,null,2)+'\n')
} finally {await browser.close()}
