// Standalone Worker build in the separate Sites checkout. No dependencies.
import {copyFileSync, mkdirSync, readFileSync} from 'node:fs'
const manifest = JSON.parse(readFileSync('.openai/hosting.json','utf8'))
if (!manifest.project_id || manifest.d1 !== 'DB' || manifest.static) throw Error('Check service bindings')
for (const path of ['.openai/hosting.json','drizzle/0000_sessions.sql','server/index.js']) {
  mkdirSync('dist/' + path.split('/')[0], {recursive:true})
  copyFileSync(path,'dist/' + path)
}
