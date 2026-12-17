// No application code invokes npm. This module is used by the explicit
// installation command and build-time integrity checks only.
import { build } from 'esbuild'
import { createHash } from 'node:crypto'
import { readFileSync, readdirSync, mkdirSync, writeFileSync, renameSync } from 'node:fs'
import { resolve, join } from 'node:path'
import { fileURLToPath } from 'node:url'

export const root = fileURLToPath(new URL('../',import.meta.url))
export const manifests = resolve(root,'engine/vis/libraries')
export const readJSON = path => JSON.parse(readFileSync(path,'utf8'))
export const registry = readJSON(join(manifests,'registry.yaml'))
export const hash = buf => createHash('sha256').update(buf).digest('hex')
const licenses = {
  'MIT': /Permission is hereby granted,\s*free of charge/i,
  'ISC': /Permission to use, copy, modify, and\/or distribute/i,
  'EPL-2.0': /Eclipse Public License - v 2\.0/i,
  'BSD-3-Clause': /Redistribution and use in source and binary forms/i,
}
function check(ok, message) {
  if (!ok) throw Error(message)
}
export function spec(name) {
  check(Object.hasOwn(registry,name),'Package not approved. A registry review is required.')
  return registry[name]
}
export function checkSource(name,row,expected=spec(name)) {
  check(row.version===expected.version && row.license===expected.license &&
    Object.hasOwn(licenses,row.license),name+': version or license mismatch')
  check(row.integrity===expected.sri && /^sha512-[A-Za-z0-9+/]{86}==$/.test(row.integrity),
    name+': SRI mismatch')
  const url=new URL(row.resolved)
  check(url.origin==='https://registry.npmjs.org' && !url.username && !url.password &&
    url.pathname.startsWith('/'+name+'/-/') && url.pathname.endsWith('.tgz'),name+': invalid source')
}
export function checkArchive(name,buf) {
  const digest='sha512-'+createHash('sha512').update(buf).digest('base64')
  check(digest===spec(name).sri,name+': archive SRI mismatch')
}
export function notice(name,dir,row) {
  const pkg=readJSON(join(dir,'package.json'))
  check(pkg.name===name && row.version===pkg.version && row.license===pkg.license,
    name+': manifest mismatch')
  const path=readdirSync(dir).find(f=>/^LICEN[SC]E(\.(md|txt))?$/i.test(f))
  check(path,name+': missing license')
  const text=readFileSync(join(dir,path),'utf8').replaceAll('\r\n','\n').trim()
  check(licenses[pkg.license]?.test(text),name+': unexpected license text')
  return [name+'@'+pkg.version+' · '+pkg.license, 'Source archive: '+row.resolved, text].join('\n')
}
export function checkLock(lock) {
  const out={}
  for(const [path,row] of Object.entries(lock.packages)) {
    if(!path) continue
    check(/^node_modules\/[a-z][\w-]+$/.test(path),'Unexpected optional dependency layout')
    const name=path.slice('node_modules/'.length)
    checkSource(name,row,Object.hasOwn(registry,name)?spec(name):
      {version:row.version,license:row.license,sri:row.integrity})
    out[name]=row
  }
  for(const [k,s] of Object.entries(registry)) if(!s.core) check(out[k],k+': missing lock')
  return out
}
export function checkBundle(name,buf) {
  const s=spec(name)
  check(buf.length<=s.maxBytes,name+': bundle too large')
  check(buf.length===s.bytes && hash(buf)===s.sha256,name+': bundle digest mismatch')
}
export function installBundle(name,buf) {
  checkBundle(name,buf)
  const dir=join(root,'.local/lib')
  mkdirSync(dir,{recursive:true})
  const dest=join(dir,spec(name).file)
  const stage=dest+'.'+process.pid+'.tmp'
  writeFileSync(stage,buf,{flag:'wx'})
  renameSync(stage,dest)
  console.log(name,spec(name).version,spec(name).license,buf.length,'bytes',hash(buf))
}
export async function bundle(name,dir,notices) {
  const s=spec(name)
  check(!s.core,'Use npm run build for the base libraries')
  const from=name+(s.entry?'/'+s.entry:'')
  // A self-contained ESM build with no external imports. The enclosing scope
  // also works inline in the nonce-bearing classic script of older documents.
  const result=await build({
    absWorkingDir:dir, stdin:{contents:'import * as api from '+JSON.stringify(from)+';\n'+
      'globalThis.'+s.alias+' = api.default ?? api;',resolveDir:dir},
    bundle:true, format:'esm',platform:'browser',target:'es2022',minify:true,write:false,
    legalComments:'inline',metafile:true,logLevel:'silent',charset:'utf8',
  })
  const used=new Set()
  for(const path of Object.keys(result.metafile.inputs)) {
    if(path==='<stdin>') continue
    const dep=path.replaceAll('\\','/').match(/^node_modules\/([^/]+)\//)?.[1]
    check(dep && Object.hasOwn(notices,dep),'Unverified input '+path)
    used.add(dep)
  }
  check(used.has(name),'Entry point missing')
  check(!Object.values(result.metafile.outputs)[0].imports.length,'External import in bundle')
  const license=[...used].sort().map(k=>notices[k]).join('\n\n').replaceAll('*/','* /')
  const out='/*!\n'+license+'\n*/\n(()=>{"use strict";\n'+result.outputFiles[0].text+'\n})();\n'
  return Buffer.from(out.replace(/<\/script/gi,'<\\/script'))
}
