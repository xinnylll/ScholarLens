// A full-size CSV, a one-row overflow and an independent grouping oracle.
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
import {mkdirSync,writeFileSync} from 'node:fs'
import {join} from 'node:path'
import {button,capture,current,output,state,study,upload} from './file_ui.mjs'
import {ready,session} from './ui.mjs'

const rowCount=50000
const columns='entry_id,period,segment,volume,returns\n'
const labels=['north','central','west','east']
const data=[], expected=new Map()
for(let i=0;i<rowCount;i++) {
  const segment=labels[i%labels.length]
  const period='2025-'+String(1+(i*7)%12).padStart(2,'0')
  const volume=10+(i*37%199)+(i%12)*4
  data.push([String(i).padStart(7,'0'),period,segment,volume,i%3].join(',')+'\n')
  const group=expected.get(period)||{total:0,indexes:[]}
  group.total+=volume
  group.indexes.push(i)
  expected.set(period,group)
}
function file(n) {
  return {name:'activity.csv',mimeType:'text/csv',buffer:Buffer.from(columns+data.slice(0,n).join(''))}
}

mkdirSync(output,{recursive:true})
await session(async p=>{
  const errors=[],external=[],responses=[],expectedRefusals=[]
  const origin=new URL(p.url()).origin
  const uploadURL=origin+'/api/files'
  let invalid=false
  p.on('pageerror',e=>errors.push(e.message))
  p.on('response',r=>{
    if (r.url()===uploadURL) responses.push(r.status())
    if (r.status()>=400 && !(invalid && r.url()===uploadURL && r.status()===400)) {
      errors.push('Unexpected response '+r.status())
    }
  })
  p.on('console',m=>{
    if (!['warning','error'].includes(m.type())) return
    // Chromium may log the rejected upload as an HTTP error. A valid run
    // must still receive that exact 400 from the expected endpoint.
    if (invalid && m.location().url===uploadURL && m.type()==='error'
        && /Failed to load resource.*400 \(Bad Request\)/.test(m.text())) {
      expectedRefusals.push(m.type())
    } else {
      errors.push(m.type()+' '+m.text().slice(0,150))
    }
  })
  await p.context().route('**/*',route=>{
    const u=new URL(route.request().url())
    if (/^https?:/.test(u.protocol) && u.origin!==origin) {
      external.push(true)
      return route.abort()
    }
    return route.continue()
  })
  await ready(p)
  const src=file(rowCount)
  const saved=await upload(p,src,{question:'Monthly sum of volume'})
  assert.equal(saved.file.count,rowCount)
  assert.equal(saved.file.facts.used,rowCount)
  assert.equal(saved.file.facts.excluded,0)
  assert.equal(saved.file.fields.length,5)
  assert.equal(saved.file.fields[0].kind,'identifier')
  assert.equal(saved.file.config.stat,'sum')
  assert.equal(saved.file.config.period,'month')
  assert.equal(saved.file.config.method,'series')
  assert.equal(saved.file.digest,createHash('sha256').update(src.buffer).digest('hex'))
  assert.equal(saved.checks.marks,12)
  assert.equal(saved.tables.observations.length,12)
  for(const [i,r] of saved.tables.observations.entries()) {
    assert.equal(r.value,expected.get(r.date).total)
    assert.deepEqual(saved.file.members.observations[i],expected.get(r.date).indexes)
  }
  await capture(p,'capacity')
  const points=p.frameLocator('iframe').locator('[data-mark]')
  await points.first().focus()
  await p.keyboard.press('Enter')
  await p.locator('.choice').click()
  const dialog=p.getByRole('dialog')
  await dialog.locator('.sourceTable tbody tr').first().waitFor()
  assert.equal(await dialog.locator('.sourceTable tbody tr').count(),20)
  assert.equal(await dialog.locator('.sourceTable tbody tr').first().locator('td').nth(1).innerText(),'0000000')
  await capture(p,'capacity-selection')
  await p.keyboard.press('Escape')
  await button(p,'Upload data').click()
  assert.deepEqual(responses,[200])
  const picker=dialog.locator('input[type=file]')
  const wrong=[{name:'rows.csv',mimeType:'text/csv',buffer:Buffer.from('x\n'+'9\n'.repeat(rowCount+1))},
    {name:'wide.csv',mimeType:'text/csv',buffer:Buffer.from('a,b,c,d,e,f\n'+'1,2,3,4,5,6\n'.repeat(41667))}]
  // Isolate the row limit and the cell limit from one another.
  invalid=true
  for(const bad of wrong) {
    const [response]=await Promise.all([
      p.waitForResponse(r=>r.url()===uploadURL,{timeout:30000}),
      picker.setInputFiles(bad)
    ])
    assert.equal(response.status(),400)
    assert.match((await response.json()).error,/50,000 rows and 250,000 cells/)
    await dialog.getByRole('alert').waitFor()
    await dialog.locator('.filePending').waitFor({state:'detached'})
    assert.equal((await state(p)).files.active.length,1)
  }
  const alert=dialog.getByRole('alert')
  await alert.waitFor({timeout:30000})
  assert.match(await alert.innerText(),/50,000 rows and 250,000 cells/)
  const screen=join(output,'capacity-over.png')
  await p.screenshot({path:screen,animations:'disabled'})
  const overflow=await alert.innerText()
  invalid=false
  await picker.setInputFiles({name:'bytes.csv',mimeType:'text/csv',buffer:Buffer.alloc(8*1024**2+1,32)})
  await dialog.getByText('Choose a non-empty file up to 8 MiB.',{exact:true}).waitFor()
  assert.equal((await state(p)).files.active.length,1)
  assert.equal(await current(p),saved.id)
  assert.deepEqual(responses,[200,400,400])
  await p.keyboard.press('Escape')
  await p.reload()
  await ready(p)
  const reopened=await study(p)
  assert.equal(reopened.id,saved.id)
  assert.deepEqual(reopened.file.facts,saved.file.facts)
  assert.deepEqual(reopened.file.members,saved.file.members)
  assert(expectedRefusals.length<=2)
  assert.deepEqual(errors,[])
  assert.deepEqual(external,[])
  const report={rows:rowCount,fields:5,cells:rowCount*5,digest:saved.file.digest,inputBytes:src.buffer.length,
    caption:saved.caption,values:saved.tables.observations.map(r=>[r.date,r.value,r.n]),
    checkedIndexes:[...expected.values()].reduce((a,v)=>a+v.indexes.length,0),
    overflow,responses,byteLimitBeforeUpload:true,refusalMessages:expectedRefusals.length,calls:saved.calls}
  writeFileSync(join(output,'capacity.json'),JSON.stringify(report,null,2)+'\n')
  console.log('Checked every source index of the 50,000-row file.',saved.caption)
  console.log('Row, cell and byte limits verified. Reload preserved the accepted study.')
},18857)
