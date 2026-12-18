// Stage only the Worker, migration and build files. The Site owns its Git checkout.
import {build} from 'esbuild'
import {copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {catalog} from './catalog.mjs'

const root = resolve('.local/sol-upload-service')
const file = resolve(root,'.openai/hosting.json')
const manifest = JSON.parse(readFileSync(file,'utf8'))
if (!manifest.project_id || manifest.static || manifest.d1 && manifest.d1 !== 'DB') throw Error('Expected an initialized Worker site')
writeFileSync(file,JSON.stringify({...manifest, d1:'DB'},null,2)+'\n')
for (const dir of ['server','drizzle']) mkdirSync(resolve(root,dir),{recursive:true})
copyFileSync('service/drizzle/0000_sessions.sql',resolve(root,'drizzle/0000_sessions.sql'))
copyFileSync('service/package-site.mjs',resolve(root,'build.mjs'))
if (!existsSync(resolve(root,'.gitignore'))) writeFileSync(resolve(root,'.gitignore'),'dist/\n.local/\n')
await build({
  stdin:{contents:"import {createService} from './service/worker.mjs'; export default createService("+JSON.stringify(catalog())+")",
    resolveDir:process.cwd(),sourcefile:'site-entry.mjs'},
  outfile:resolve(root,'server/index.js'), bundle:true, format:'esm', platform:'browser',target:'es2022',charset:'utf8',
})
console.log('Staged service. Build the Worker from the Sites checkout.')
