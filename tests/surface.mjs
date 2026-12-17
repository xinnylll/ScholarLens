import assert from 'node:assert/strict'
import { execFileSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { chromium } from 'playwright'
import { openPreview,loadPreview } from '../scripts/inspect-frame.mjs'

execFileSync('python',['-X','utf8','-m','tests.scale','--canvas'],{stdio:'inherit'})
const browser=await chromium.launch({channel:process.env.SL_BROWSER||'chrome',chromiumSandbox:true,
  args:['--disable-background-networking']})
try {
  const page=await openPreview(browser,{width:390,height:410})
  const {frame}=await loadPreview(page,readFileSync('.local/scale/canvas.html','utf8'))
  const selected=async expected=>{
    await page.waitForFunction(o=>JSON.stringify(events.filter(e=>e.kind==='selection').at(-1)?.payload)
      ===JSON.stringify(o),expected,{timeout:1300})
  }
  await page.mouse.move(50,80)
  assert.equal(await frame.locator('#tip').textContent(),'First')
  await page.mouse.click(50,80)
  await selected({samples:[0]})
  await page.keyboard.down('Shift')
  await page.mouse.click(240,80)
  await page.keyboard.up('Shift')
  await selected({samples:[0,1]})
  await page.mouse.click(150,80)
  await selected({lines:[0]})
  await page.keyboard.press('Home')
  await page.keyboard.press('Enter')
  await selected({samples:[0]})
  await page.keyboard.press('ArrowRight')
  await page.keyboard.press('Enter')
  await selected({samples:[1]})
  await frame.getByRole('button',{name:'Pan'}).click()
  await page.mouse.move(80,100)
  await page.mouse.click(80,100)
  await selected({samples:[0]})
  await page.mouse.click(175,100)
  await selected({lines:[0]})
  await page.evaluate(()=>document.querySelector('iframe').contentWindow.postMessage({kind:'reset',token:''},'*'))
  await page.waitForFunction(()=>events.filter(e=>e.kind==='ready').length===2)
  assert.equal(await frame.locator('canvas').count(),2)
  await page.mouse.click(50,80)
  await selected({samples:[0]})
  console.log('Canvas hit index, point priority, segment, shift, keyboard, transformed coordinates and reset passed')
} finally {await browser.close()}
