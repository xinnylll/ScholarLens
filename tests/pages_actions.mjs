import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { readFileSync, writeFileSync } from 'node:fs'
import { join, resolve } from 'node:path'
import { pathToFileURL } from 'node:url'

export const inputs = [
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
export const input = name => join('.local/file-review/inputs',name)
export const button = (p,name) => p.getByRole('button',{name, exact:typeof name === 'string'})
export const digest = bytes => createHash('sha256').update(bytes).digest('hex')
export const marks = p => p.frameLocator('iframe.figure').locator('[data-mark]')
export const synthetic = (name,body) => ({name, mimeType:'text/plain', buffer:Buffer.from(body)})
export const visible = async (p, selector, timeout=30000) => {
  await p.locator(selector+', .notice').first().waitFor({timeout})
  if (await p.locator('.notice').count()) throw Error('Unexpected UI notice: '+(await p.locator('.notice').innerText()).slice(0,200))
}

export async function settled(p, previous) {
  if (previous) await p.waitForFunction(old => !old?.isConnected || !!document.querySelector('.notice'),previous,{timeout:40000})
  await visible(p,'.result',45000)
  await marks(p).first().waitFor({state:'attached'})
  await p.locator('.busy').waitFor({state:'detached'})
}

// Nested sandbox DOMs can be attached before Chrome composites their frames.
// Check the central region of the actual saved PNG, outside headers and controls.
async function painted(p, img) {
  return p.evaluate(async encoded=>{
    const bytes=Uint8Array.from(atob(encoded),ch=>ch.charCodeAt(0))
    const bitmap=await createImageBitmap(new Blob([bytes],{type:'image/png'}))
    const ctx=new OffscreenCanvas(bitmap.width,bitmap.height).getContext('2d')
    ctx.drawImage(bitmap,0,0)
    bitmap.close()
    return Array.from(document.querySelectorAll('.linkedSurface > iframe'),side=>{
      const r=side.getBoundingClientRect()
      const x=Math.round(r.left+scrollX), y=Math.round(r.top+scrollY)
      const rgba=ctx.getImageData(x,y+r.height*.15,r.width,r.height*.7).data
      let ink=0
      for(let i=0;i<rgba.length;i+=4){
        if(rgba[i+3]>100 && rgba[i]+rgba[i+1]+rgba[i+2]<530) ink++
      }
      return ink
    })
  },img.toString('base64'))
}

export async function capture(p, dir, name, linkedFrames=0) {
  await p.evaluate(()=>document.fonts.ready)
  const spill = await p.evaluate(()=>document.documentElement.scrollWidth - innerWidth)
  assert.ok(spill <= 1, name + ' horizontally overflowed by '+spill)
  const path=join(dir,name+'.png')
  const options={fullPage:true,animations:'disabled',scale:'css'}
  if(!linkedFrames) return p.screenshot({...options,path})
  await p.waitForFunction(n=>{
    const surfaces=document.querySelectorAll('.linkedSurface')
    return surfaces.length===n && [...surfaces].every(
      el=>Number(el.dataset.draw)>0 && !el.querySelector('[role=status],[role=alert]'))
  },linkedFrames,{timeout:45000})
  // A full-page screenshot omits a sandbox entirely outside the viewport.
  // Keep both panels at least partly in view, including the stacked phone layout.
  await p.locator(linkedFrames===2?'.linkedGrid':'.linkedSurface').evaluate(
    el=>el.scrollIntoView({block:'center',behavior:'instant'}))
  let ink=[]
  for(let i=0;i<6;i++) {
    const png=await p.screenshot(options)
    ink=await painted(p,png)
    if(ink.length===linkedFrames && ink.every(count=>count>140)) {
      writeFileSync(path,png)
      return
    }
    await p.waitForTimeout(200)
  }
  throw Error('Incomplete rendering in '+name+': '+JSON.stringify(ink))
}

export async function upload(p,file,sheet,question='') {
  if (await p.locator('.result').count()) await button(p,'New file').click()
  await p.locator('#starter').fill(question)
  const [dialog] = await Promise.all([p.waitForEvent('filechooser'),p.locator('.pick').click()])
  await dialog.setFiles(file)
  if (sheet) {
    await visible(p,'dialog[open]')
    await button(p.getByRole('dialog'),sheet).click()
  }
  await settled(p)
}

export async function save(p,dir,key,format='json') {
  await button(p,'Export').click()
  const choice = button(p.getByRole('dialog'), format==='json' ? /Analysis record/ : /Interactive HTML/)
  const [dl] = await Promise.all([p.waitForEvent('download'),choice.click()])
  const path=join(dir,key+'.'+format)
  await dl.saveAs(path)
  await p.locator('dialog').waitFor({state:'detached'})
  return format === 'json' ? JSON.parse(readFileSync(path,'utf8')) : path
}

export async function offline(context,path,doc) {
  const isolated = await context.browser().newContext({offline:true,viewport:{width:1050,height:800}})
  try {
    const page = await isolated.newPage()
    page.setDefaultTimeout(9000)
    const errors=[], requests=[]
    page.on('pageerror',e=>errors.push(e.message.slice(0,120)))
    page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,120))})
    page.on('request',req=>{if(/^https?:/.test(req.url()))requests.push(req.method())})
    await page.goto(pathToFileURL(resolve(path)).href)
    assert.equal(await page.locator('h1').textContent(),doc.title)
    assert.equal(await page.locator('body > p').first().textContent(),doc.caption)
    const frame = page.frameLocator('iframe')
    const list = frame.locator('[data-mark]')
    await list.first().waitFor({state:'attached'})
    assert.equal(await list.count(),doc.checks.marks)
    await list.first().focus()
    await page.keyboard.press('Enter')
    assert.equal(await frame.locator('.sl-selected').count(),1)
    await page.keyboard.press('Enter')
    assert.equal(await frame.locator('.sl-selected').count(),0)
    assert.deepEqual([errors,requests],[[],[]])
  } finally {await isolated.close()}
}

export async function receipt(p,dir,key,method,file) {
  const doc=await save(p,dir,key)
  assert.equal(doc.file.config.method,method)
  assert.equal(doc.file.digest,digest(typeof file === 'string'?readFileSync(file):file.buffer))
  assert.equal(await p.locator('.finding').textContent(),doc.caption)
  assert.equal(await p.locator('h1').textContent(),doc.title)
  assert.equal(doc.checks.marks,await marks(p).count())
  assert.equal(doc.calls,0)
  assert.equal(doc.trace.at(-1).cost,0)
  assert.equal(doc.checks.views.length,3)
  assert.equal(await p.locator('iframe').count(),1)
  assert.equal(await p.locator('iframe').getAttribute('sandbox'),'allow-scripts')
  for (const view of doc.checks.views) {
    assert(view.tooltip && view.select && view.keyboard_select)
    assert(view.bindings.length && view.bindings.every(b=>b.coverage===1))
  }
  console.log(key,doc.file.facts.used,'source rows',doc.checks.marks,'marks',method)
  return doc
}

export async function follow(p,text) {
  const old=await p.locator('iframe.figure').elementHandle()
  await p.locator('#follow').fill(text)
  await button(p,'Run question').click()
  await settled(p,old)
}

export async function clear(p) {
  await button(p,'History').click()
  await button(p,'Clear workspace').click()
  await button(p,'Clear all').click()
  await p.locator('nav').getByText('History').waitFor({state:'detached'})
  await visible(p,'.pick')
  await p.getByText('Browser analysis ready',{exact:true}).waitFor({timeout:90000})
}
