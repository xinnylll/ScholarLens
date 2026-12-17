// One unrecognized filename, two actual byte sequences, opposing questions.
// The input and downloaded records can be inspected independently after the test.
import assert from 'node:assert/strict'
import {mkdirSync, writeFileSync, readFileSync, copyFileSync} from 'node:fs'
import {join} from 'node:path'
import {createHash} from 'node:crypto'
import {button, capture, current, filesSession, output, upload, waitForFile} from './file_ui.mjs'
import {ready} from './ui.mjs'

const base='.local/file-questions'
mkdirSync(base,{recursive:true})
const name='月度记录.csv'
function file(last) {
  return {name,mimeType:'text/csv',buffer:Buffer.from(
    '日期,地区,销售额,退款\n2026-01-10,北区,110,10\n2026-01-16,南区,60,4\n2026-02-03,北区,35,2\n'+
    '2026-01-18,东区,10,1\n2026-02-18,北区,95,6\n2026-02-19,南区,'+last+',2\n','utf8')}
}
const first=file(120), second=file(0)
for(const [key,src] of [['A',first],['B',second]]) {
  mkdirSync(join(base,key),{recursive:true})
  writeFileSync(join(base,key,name),src.buffer)
}
const log=[]
async function record(p,tag,doc,source) {
  const digest=createHash('sha256').update(source.buffer).digest('hex')
  assert.equal(doc.file.digest,digest)
  assert.equal(doc.file.name,name)
  assert.equal(doc.file.facts.used,6)
  assert.equal(await p.locator('.answer > p').innerText(),doc.caption)
  assert.deepEqual(doc.file.members.observations.flat().sort(),[0,1,2,3,4,5])
  assert.equal(await p.frameLocator('iframe').locator('[data-mark]').count(),doc.tables.observations.length)
  await capture(p,tag)
  copyFileSync(join(output,tag+'.png'),join(base,tag+'.png'))
  // Save the record as downloaded, rather than reconstructing it.
  await button(p,'Export').click()
  const item=p.locator('.pop').getByText('Analysis record',{exact:true})
  await item.waitFor()
  const [exported]=await Promise.all([p.waitForEvent('download'),item.press('Enter')])
  await exported.saveAs(join(base,tag+'.json'))
  await p.locator('.pop').waitFor({state:'detached'})
  const stored=JSON.parse(readFileSync(join(base,tag+'.json'),'utf8'))
  assert.deepEqual(stored.file,doc.file)
  assert.equal(stored.caption,doc.caption)
  assert.equal(stored.trace.at(-1).calls,0)
  const rows=source.buffer.toString('utf8').trimEnd().split('\n').slice(1).map(line=>line.split(','))
  for(const [i,row] of stored.tables.observations.entries()) {
    const cfg=stored.file.config
    const keys=rows.map(r=>cfg.period==='month'?r[cfg.x].slice(0,7):r[cfg.x])
    const members=keys.flatMap((s,j)=>s===(row.date||row.label)?[j]:[])
    assert.deepEqual(members,stored.file.members.observations[i])
    const values=members.map(j=>Number(rows[j][cfg.y]))
    const sum=values.reduce((a,b)=>a+b,0)
    const expected=cfg.method==='counts'?members.length:cfg.stat==='sum'?sum:sum/members.length
    assert.equal(row.value,expected)
  }
  let html
  if(doc.file.config.period==='month') {
    await button(p,'Export').click()
    const offline=p.locator('.pop').getByText('Offline HTML',{exact:true})
    await offline.waitFor()
    const [download]=await Promise.all([p.waitForEvent('download'),offline.press('Enter')])
    await download.saveAs(join(base,tag+'.html'))
    await p.locator('.pop').waitFor({state:'detached'})
    const bytes=readFileSync(join(base,tag+'.html'))
    assert(bytes.includes(Buffer.from(doc.caption)))
    html=createHash('sha256').update(bytes).digest('hex')
  }
  const record=createHash('sha256').update(readFileSync(join(base,tag+'.json'))).digest('hex')
  log.push({tag,input:source===first?'A':'B',digest,record,html,question:doc.question,caption:doc.caption,method:doc.file.config})
  console.log(tag,doc.caption)
}
async function ask(p,text) {
  const before=await current(p)
  const field=p.getByRole('textbox',{name:'Ask a question'})
  await field.fill(text)
  await field.press('Enter')
  const doc=await waitForFile(p,before)
  assert.equal(doc.parent,before)
  return doc
}

await filesSession(async p=>{
  await ready(p)
  const question='按月统计销售额总和'
  const up=await upload(p,first,{question})
  assert.equal(up.file.config.stat,'sum')
  assert.equal(up.file.config.period,'month')
  assert.deepEqual(up.tables.observations.map(r=>r.value),[180,250])
  assert.match(up.caption,/increased by 70/)
  await record(p,'month-increase',up,first)
  const low=await ask(p,'哪个地区平均销售额最低')
  assert.equal(low.file.config.focus,'lowest')
  assert.deepEqual(low.tables.observations.map(r=>r.value),[10,80,90])
  assert.match(low.caption,/东区.*lowest.*10/)
  await record(p,'region-low',low,first)
  await p.locator('.editFile').click()
  const dialog=p.getByRole('dialog')
  const focus=dialog.getByLabel('Highlight', {exact:true})
  assert.equal(await focus.inputValue(),'lowest')
  await focus.selectOption('highest')
  await button(dialog,'Run analysis').click()
  const high=await waitForFile(p,low.id)
  assert.deepEqual(high.tables.observations.map(r=>r.value),[90,80,10])
  assert.match(high.caption,/南区.*highest.*90/)
  await record(p,'region-high',high,first)
  const counts=await ask(p,'各地区有多少条记录')
  assert.equal(counts.file.config.method,'counts')
  assert.deepEqual(counts.tables.observations.map(r=>r.value),[3,2,1])
  await record(p,'region-count',counts,first)
  const down=await upload(p,second,{question})
  assert.notEqual(down.file.id,up.file.id)
  assert.notEqual(down.file.digest,up.file.digest)
  assert.equal(down.parent,null)
  assert.deepEqual(down.tables.observations.map(r=>r.value),[180,130])
  assert.match(down.caption,/decreased by 50/)
  await record(p,'month-decrease',down,second)
  const original=await p.request.get('/api/version/'+up.id).then(r=>r.json())
  assert.deepEqual(original.file.facts,up.file.facts)
  const limited=await ask(p,'预测未来销售额趋势')
  assert.equal(limited.file.facts.summaryOnly,true)
  assert.match(limited.caption,/^Descriptive summary only\./)
  await record(p,'summary-only',limited,second)
},18856)

writeFileSync(join(base,'questions.json'),JSON.stringify(log,null,2)+'\n')
console.log('Two same-name files. Six checked browser revisions and no stale caption.')
