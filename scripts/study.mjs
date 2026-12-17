// Launch only the scripted acceptance studies, using the project's venv
// when present. No credentials are passed to the mock driver or browser.
import { delimiter,join,resolve } from 'node:path'
import { existsSync } from 'node:fs'
import { spawnSync } from 'node:child_process'
const [name,...args]=process.argv.slice(2)
if(!['intent','scale','preview'].includes(name))throw Error('Unknown study')
const dir=resolve('.venv',process.platform==='win32'?'Scripts':'bin')
const python=join(dir,process.platform==='win32'?'python.exe':'python')
const env=Object.fromEntries(Object.entries(process.env).filter(([key])=>
  !/auth|token|secret|pass(word)?|key|endpoint|provider|trace|debug|cookie/i.test(key)))
const pathKey=Object.keys(env).find(k=>k.toLowerCase()==='path')||'PATH'
if(existsSync(python))env[pathKey]=dir+delimiter+env[pathKey]
const result=spawnSync(existsSync(python)?python:'python',['-X','utf8','-m','tests.'+name,...args],
  {env,stdio:'inherit'})
if(result.error)throw result.error
process.exitCode=result.status??1
