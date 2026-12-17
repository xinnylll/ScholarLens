// Run only against the loopback copy. Exercise typed file limits, drag/drop and retry.
import assert from 'node:assert/strict'
import { mkdirSync } from 'node:fs'
import { join } from 'node:path'
import { session, artifacts } from './pages_host.mjs'
import { button, synthetic, receipt, visible, settled } from './pages_actions.mjs'

const dir=join(artifacts,'limits')
mkdirSync(dir,{recursive:true})
const columns='entry_id,period,segment,volume,returns\n'
const labels=['north','central','west','east']
const data=[], expected=new Map()
for(let i=0;i<50000;i++) {
  const period='2025-'+String(1+(i*7)%12).padStart(2,'0')
  const volume=10+(i*37%199)+(i%12)*4
  data.push([String(i).padStart(7,'0'),period,labels[i%4],volume,i%3].join(',')+'\n')
  const group=expected.get(period)||{total:0,indexes:[]}
  group.total+=volume
  group.indexes.push(i)
  expected.set(period,group)
}
const body=columns+data.join('')
await session(false,async(p,ctx,url)=>{
  const errors=[]
  p.on('pageerror',e=>errors.push(e.message.slice(0,120)))
  // A corrupted cached engine must fail before any uploaded file is read.
  const corrupt=async route=>route.fulfill({status:200,body:'invalid',contentType:'application/zip'})
  await ctx.route('**/browser/engine.zip*',corrupt)
  await p.goto(url+'#files')
  await button(p,'Retry').waitFor({timeout:45000})
  assert(await p.locator('.pick').isDisabled())
  await ctx.unroute('**/browser/engine.zip*',corrupt)
  await button(p,'Retry').click()
  await p.getByText('Browser analysis ready',{exact:true}).waitFor({timeout:60000})
  await ctx.setOffline(true)
  const t=Date.now()
  await p.locator('#starter').fill('Monthly sum of volume')
  const transfer=await p.evaluateHandle(body=>{
    const value=new DataTransfer()
    value.items.add(new File([body],'activity.csv',{type:'text/csv'}))
    return value
  },body)
  await p.locator('.drop').dispatchEvent('drop',{dataTransfer:transfer})
  await visible(p,'.result',76000)
  await settled(p)
  const elapsed=Date.now()-t
  const record=await receipt(p,dir,'capacity','series',synthetic('activity.csv',body))
  assert.equal(record.file.count,50000)
  assert.equal(record.file.facts.used,50000)
  assert.equal(record.tables.observations.length,expected.size)
  record.tables.observations.forEach((r,i)=>{
    const group=expected.get(r.date)
    assert.equal(r.value,group.total)
    assert.deepEqual(record.file.members.observations[i],group.indexes)
  })
  await button(p,'New file').click()
  await p.locator('input[type=file]').setInputFiles(synthetic('overflow.csv',body+data[0]))
  await p.locator('.notice').waitFor({timeout:45000})
  assert.match(await p.locator('.notice').innerText(),/50,000 rows/)
  await button(p,'Dismiss').click()
  await button(p,'History').click()
  assert.equal(await p.locator('.historyFile').count(),1)
  await p.locator('.historyRun').first().click()
  await settled(p)
  assert.equal(await p.locator('.finding').textContent(),record.caption)
  assert.deepEqual(errors,[])
  console.log('Bad engine rejected and retried. 50,000 × 5, all membership indexes matched in',elapsed,'ms. Overflow rejected.')
})
