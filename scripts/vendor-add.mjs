import { spawnSync } from 'node:child_process'
import { mkdirSync, readFileSync, copyFileSync, mkdtempSync } from 'node:fs'
import { join } from 'node:path'
import { spec, manifests, readJSON, root, checkLock, notice, checkArchive,
  installBundle, bundle, hash } from './vendor-lib.mjs'

const [name,...args]=process.argv.slice(2)
if(args.length || !name) throw Error('Usage: npm run vendor:add <approved-package>')
const target=spec(name)
if(target.core) throw Error('Use npm run build for core libraries')
const lock=readJSON(join(manifests,'package-lock.json'))
const sources=checkLock(lock)
const work=join(root,'.local/vendor')
mkdirSync(work,{recursive:true})
const dir=mkdtempSync(join(work,'input-'))
for(const f of ['package.json','package-lock.json']) copyFileSync(join(manifests,f),join(dir,f))
function npm(...argv) {
  if(!process.env.npm_execpath) throw Error('Use npm run vendor:add')
  // Never inherit provider keys, user npm registries or authentication tokens.
  const env=Object.fromEntries(Object.entries(process.env).filter(([k])=>
    /^(PATH|SYSTEMROOT|WINDIR|TEMP|TMP|USERPROFILE|LOCALAPPDATA|APPDATA|HOME|npm_config_offline)$/i.test(k)))
  const r=spawnSync(process.execPath,[process.env.npm_execpath,...argv,'--registry=https://registry.npmjs.org',
    '--userconfig='+join(dir,'.empty-npmrc'),'--globalconfig='+join(dir,'.empty-global'),
    '--ignore-scripts','--no-audit','--no-fund','--no-update-notifier','--fetch-retries=1',
    '--fetch-timeout=30000'],{cwd:dir,env,encoding:'utf8',timeout:120000})
  if(r.status!==0) throw Error('Isolated npm '+argv[0]+' failed. Check the approved registry or offline cache.')
  return r.stdout
}
// ci checks the SRI of every transitive dependency in a fresh, isolated tree.
npm('ci')
const notices={}
for(const [pkg,row] of Object.entries(sources)) notices[pkg]=notice(pkg,join(dir,'node_modules',pkg),row)
const seen=new Set()
async function install(pkg) {
  if(seen.has(pkg)) return
  seen.add(pkg)
  const s=spec(pkg)
  for(const dep of s.requires) await install(dep)
  const [packed]=JSON.parse(npm('pack',sources[pkg].resolved,'--json'))
  if(!/^[a-z0-9.-]+\.tgz$/.test(packed.filename)) throw Error('Invalid archive name')
  checkArchive(pkg,readFileSync(join(dir,packed.filename)))
  const buf=await bundle(pkg,dir,notices)
  console.log('Verified source and license for',pkg,'· compiled',buf.length,'bytes · SHA-256',hash(buf))
  installBundle(pkg,buf)
}
await install(name)
