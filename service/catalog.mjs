// Build-time projection. No file data, recordings or provider configuration.
import {readFileSync, readdirSync} from 'node:fs'
import {roles} from './policy.mjs'
const read = path => readFileSync(new URL('../engine/' + path, import.meta.url),'utf8')
export function catalog() {
  const methods = {}
  for (const [id,m] of Object.entries(JSON.parse(read('files/methods.yaml')))) {
    methods[id] = {label:m.label,roles:m.roles,stats:m.stats,focus:m.focus ?? [],periods:m.periods ?? []}
  }
  const designs = {}
  const dir = 'vis/techniques/'
  for (const path of readdirSync(new URL('../engine/' + dir,import.meta.url)).sort()) {
    if (!path.endsWith('.yaml')) continue
    const card = JSON.parse(read(dir + path)), p = card.parameters
    if (!p?.local) continue
    for (const v of [{...card,local:p.local},...p.variants ?? []]) {
      const {id,name,algorithm,local:{accepts,marks}} = v
      if (Object.hasOwn(designs,id) || !p.selections || accepts !== p.local.accepts) throw Error('Invalid local view')
      designs[id] = {name,algorithm,accepts,marks,fields:p.selections}
    }
  }
  const prompts = Object.fromEntries(roles.map(key => [key,read('prompts/file-' + key + '.v1.md').trim()]))
  return {methods,designs,prompts}
}
