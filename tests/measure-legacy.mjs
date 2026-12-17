import { execFileSync } from 'node:child_process'
import { readFileSync, writeFileSync } from 'node:fs'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'
import { inspect } from '../scripts/inspect-frame.mjs'

execFileSync('python',['-X','utf8','-m','tests.measure_legacy'],{stdio:'inherit'})
const browser=await chromium.launch({channel:process.env.SL_BROWSER||'chrome',chromiumSandbox:true,
  args:['--disable-background-networking']})
const get=name=>JSON.parse(readFileSync('.local/geometry-'+name+'.json','utf8'))
try {
  const input=get('network'),bundle=get('bundle')
  assert.deepEqual(input.tables,bundle.tables)
  assert.equal(input.fingerprint,bundle.fingerprint)
  const report={version:1,browser:browser.version(),fingerprint:input.fingerprint}
  for(const [name,fixture] of [['years',get('years')],['network',input],['bundle',bundle]]) {
    if(name==='bundle')fixture.baseline={id:'network',views:report.network}
    const {views}=await inspect(browser,fixture,{auditOnly:true})
    report[name]=views
    for(const v of views) {
      const g=v.network
      console.log(name,v.width,'×',v.height,v.issues.join(','),
        g?[g.edge_coverage,g.edge_crossings,g.ink_pixels,g.ink_ratio,g.ambiguity]:v.layout.domain)
    }
  }
  writeFileSync('.local/legacy-metrics.json',JSON.stringify(report,null,2)+'\n')
  for(const id of ['discrete_smoothing','truncated_axis','missing_interval'])
    assert(report.years[0].issues.includes(id),id)
  const [base]=report.network,[candidate]=report.bundle
  assert.equal(candidate.network.edge_coverage,1)
  assert.equal(candidate.network.ink_ratio,candidate.network.ink_pixels/base.network.ink_pixels)
  assert.equal(candidate.network.weighted_ink_ratio,candidate.network.weighted_pixels/base.network.weighted_pixels)
  assert(candidate.network.ambiguity>=0 && candidate.network.ambiguity<=1)
} finally {await browser.close()}
