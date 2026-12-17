import { join } from 'node:path'
import { readFileSync } from 'node:fs'
import { root, readJSON, checkSource, notice, installBundle, registry } from './vendor-lib.mjs'

const lock=readJSON(join(root,'package-lock.json'))
for (const [pkg,s] of Object.entries(registry)) {
  if (!s.core) continue
  const dir=join(root,'node_modules',pkg)
  const row=lock.packages['node_modules/'+pkg]
  checkSource(pkg,row)
  notice(pkg,dir,row)
  installBundle(pkg,readFileSync(join(dir,s.entry)))
}
