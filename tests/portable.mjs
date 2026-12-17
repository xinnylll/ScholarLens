import {spawn} from 'node:child_process'
import {once} from 'node:events'
import {join,delimiter} from 'node:path'
import {createInterface} from 'node:readline'
import {checkLocal} from './file_launch.mjs'

const [home,channel]=process.argv.slice(2)
const allowed=new Set(('WINDIR SYSTEMROOT COMSPEC SYSTEMDRIVE TEMP TMP USERPROFILE LOCALAPPDATA APPDATA '+
  'PROGRAMFILES PROGRAMFILES(X86) PROGRAMW6432 PROGRAMDATA ALLUSERSPROFILE HOMEDRIVE HOMEPATH USERNAME '+
  'USERDOMAIN PROCESSOR_ARCHITECTURE NUMBER_OF_PROCESSORS OS').split(' '))
const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>allowed.has(k.toUpperCase())))
const win=process.env.SystemRoot
env.PATH=join(win,'System32')+delimiter+win
// A non-secret sentinel must be removed by the launcher.
env.SL_PROVIDER='disabled-test-sentinel'
env.OPENAI_API_KEY='inert-local-test'
const args=['-I','-B','-X','utf8','-m','scripts.reviewer','--no-open']
if (channel==='msedge') args.push('--edge')
const proc=spawn(join(home,'runtime','python.exe'),args,
  {cwd:home,env,stdio:['ignore','pipe','inherit'],windowsHide:true})
const lines=createInterface({input:proc.stdout})
const exit=once(proc,'exit')
let timer
try {
  const url=await Promise.race([
    new Promise((resolve,reject)=>{
      timer=setTimeout(()=>reject(Error('Startup timed out')),35000)
      lines.on('line',s=>{if(s.startsWith('http://127.0.0.1:')) resolve(s)})
    }),
    exit.then(()=>{throw Error('Packaged app exited before it was ready')}),
  ])
  clearTimeout(timer)
  await checkLocal(url,join(home,'samples'),channel)
} finally {
  clearTimeout(timer)
  lines.close()
  if(proc.exitCode===null) proc.kill()
  await exit
}
