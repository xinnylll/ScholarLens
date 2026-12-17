import { chromium } from 'playwright'
import { execFileSync } from 'node:child_process'
import { readFileSync,existsSync } from 'node:fs'
import assert from 'node:assert/strict'
import { checkBundle, checkArchive, checkSource, checkLock, spec, registry, readJSON } from '../scripts/vendor-lib.mjs'

const lock=readJSON('engine/vis/libraries/package-lock.json')
const rows=checkLock(lock)
assert.throws(()=>spec('unknown'),/not approved/)
assert.throws(()=>checkSource('sigma',{...rows.sigma,integrity:'sha512-123'}),/SRI/)
assert.throws(()=>checkSource('elkjs',{...rows.elkjs,license:'unreviewed'}),/license/)
assert.throws(()=>checkSource('graphology',{...rows.graphology,resolved:'file:test.tgz'}),/source/)
assert.throws(()=>checkArchive('sigma',Buffer.from('invalid')),/SRI/)
assert.throws(()=>checkBundle('d3-sankey',Buffer.from('invalid')),/digest/)
execFileSync('python',['-X','utf8','-m','tests.libraries'],{stdio:'inherit'})
const tests={flow:['d3-sankey','3/true'],layers:['elkjs','2/true'],index:['graphology','2/true'],gpu:['sigma',null]}
const browser=await chromium.launch({channel:process.env.SL_BROWSER||'chrome',chromiumSandbox:true,
  args:['--disable-background-networking','--use-angle=swiftshader']})
try {
  for(const [key,[pkg,expected]] of Object.entries(tests)) {
    const library='.local/lib/'+registry[pkg].file
    if(!existsSync(library) && !process.argv.includes('--required')){
      console.log('Optional bundle absent, run npm run vendor:add '+pkg)
      continue
    }
    checkBundle(pkg,readFileSync(library))
    const page=await browser.newPage({offline:true})
    const errors=[]
    page.on('pageerror',e=>errors.push(e.message.slice(0,160)))
    const origin='http://127.0.0.1/preview'
    await page.route('**/*',r=>r.request().url()===origin?r.fulfill({
      contentType:'text/html',body:'<iframe sandbox="allow-scripts" width="600" height="380"></iframe>',
    }):r.abort())
    await page.goto(origin)
    await page.evaluate(html=>{
      const f=document.querySelector('iframe')
      window.result=null
      addEventListener('message',e=>{if(e.source===f.contentWindow)window.result=e.data})
      f.srcdoc=html
    },readFileSync('.local/library-tests/'+key+'.html','utf8'))
    await page.waitForFunction(()=>window.result!==null,null,{timeout:8000}).catch(()=>{})
    const result=await page.evaluate(()=>window.result)
    assert.deepEqual(errors,[],pkg+' '+JSON.stringify(errors))
    assert.equal(result?.kind,'ready',pkg+' '+String(result?.payload))
    const frame=page.frames()[1]
    if(expected) assert.equal(await frame.locator('#chart').textContent(),expected)
    else {
      const gl=await frame.evaluate(()=>[...document.querySelectorAll('canvas')].some(c=>{
        const gl=c.getContext('webgl2')||c.getContext('webgl')
        return gl && !gl.isContextLost() && gl.drawingBufferWidth>0
      }))
      assert(gl,'WebGL context not initialized')
    }
    await page.close()
    console.log('Offline library smoke passed:',pkg,registry[pkg].version)
  }
} finally { await browser.close() }
