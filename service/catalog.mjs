// Build-time projection. No file data, recordings or provider configuration.
import {readFileSync, readdirSync} from 'node:fs'
import {roles} from './policy.mjs'
const read = path => readFileSync(new URL('../engine/' + path, import.meta.url),'utf8')
export function catalog() {
  const methods = {}
  for (const [id,m] of Object.entries(JSON.parse(read('files/methods.yaml')))) {
    if (!m.capabilities?.trim()) throw Error('Method needs a description of available calculations')
    methods[id] = {label:m.label,capabilities:m.capabilities,outputs:m.outputs,roles:m.roles,stats:m.stats,
      focus:m.focus ?? [],periods:m.periods ?? []}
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
  // Share eligible presentation choices with the Planner. Only the browser knows
  // the measured size. The actual view set is checked again after computation.
  for (const method of Object.values(methods)) {
    if (!method.outputs?.length) throw Error('Missing method output schema')
    method.presentations = method.outputs.map(accepts => {
      const choices = Object.values(designs).filter(d => d.accepts === accepts)
        .map(d => d.name + ' — ' + d.algorithm)
      if (!choices.length) throw Error('No compatible presentation for ' + accepts)
      return choices
    })
  }
  const prompts = Object.fromEntries(roles.map(key => [key,read('prompts/file-' + key + '.v1.md').trim()]))
  return {methods,designs,prompts}
}
