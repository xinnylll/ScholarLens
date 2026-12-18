import { build } from 'esbuild'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { relative, sep } from 'node:path'

const { previews, frame, worker, hashes, recording } = JSON.parse(readFileSync(0, 'utf8'))
// This origin can receive only explicitly approved file requests. It holds no assets.
const {origin:service, audience} = JSON.parse(readFileSync('pages/file-access.json', 'utf8'))
if (new URL(service).origin !== service || !service.startsWith('https://') ||
    !['owner','reviewers'].includes(audience)) throw Error('Invalid file service settings')
// Only release identifiers and public hashes enter the bundle. The analysis
// worker has no replay reader, and the runtime fetches a result only on demand.
const {release, files:exportsByType} = JSON.parse(readFileSync('docs/file-runs/sol-v1/manifest.json','utf8'))
const runs = {release, files:Object.fromEntries(Object.entries(exportsByType).map(([k,f]) =>
  [k,{json:f.json_sha256,html:f.html_sha256,source:f.source_sha256}]))}
const compiled = await build({
  entryPoints: { app: 'pages/main.tsx' }, outdir: 'browser', minify: true, write: false,
  bundle: true, target: 'es2022', charset: 'utf8', legalComments: 'inline', metafile: true,
  loader: { '.woff2': 'file' }, assetNames: '[name]',
  define: { __FILE_SERVICE__: JSON.stringify(service), __REVIEWERS__: JSON.stringify(audience === 'reviewers'),
    __FILE_RUNS__: JSON.stringify(runs), __RECORDING__: JSON.stringify(recording), __PREVIEWS__: JSON.stringify(previews), __FRAME__: JSON.stringify(frame), __WORKER__: JSON.stringify(worker) },
})
const files = {}
for (const path of Object.keys(compiled.metafile.inputs)) {
  if (!['<define:__PREVIEWS__>', '<define:__RECORDING__>', '<define:__FILE_RUNS__>'].includes(path) && !/^(pages\/|node_modules\/|src\/(Files\.tsx|types\.ts|files\.css|Lens\.tsx|LinkedRows\.tsx|linked\.css|GateReport\.tsx|Review\.tsx|reviewLanguage\.ts|metrics\.ts|review\.css)$)/.test(path)) {
    throw Error('Unexpected browser dependency ' + path)
  }
}
for (const f of compiled.outputFiles) {
  const name = relative('browser', f.path).split(sep).join('/')
  if (!/^[a-z0-9-]+\.(js|css|woff2)$/.test(name)) throw Error('Unexpected output name')
  files[name] = Buffer.from(f.contents)
}
const security = (name) => {
  const digest = createHash('sha384').update(files[name]).digest()
  return './browser/' + name + '?v=' + digest.toString('hex').slice(0, 16) + '" integrity="sha384-' + digest.toString('base64')
}
if (['/api/', 'Authorization:', '/chat/completions', 'FILE_PROVIDER_KEY', 'FILE_SIGNING_KEY'].some(
  marker => files['app.js'].includes(marker))) throw Error('Unexpected provider client')
files['index.html'] = Buffer.from(readFileSync('pages/index.html', 'utf8')
  .replace('__TRUSTED_FRAME_HASHES__', hashes)
  .replace('__FILE_SERVICE__',service)
  .replace('__STYLE__', security('app.css'))
  .replace('__APP__', security('app.js')))
process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(files).map(([k, bytes]) => [k, bytes.toString('base64')]))))
