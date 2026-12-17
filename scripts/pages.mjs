import { build } from 'esbuild'
import { readFileSync } from 'node:fs'
import { createHash } from 'node:crypto'
import { relative, sep } from 'node:path'

const { previews, frame, worker, hashes, recording } = JSON.parse(readFileSync(0, 'utf8'))
const compiled = await build({
  entryPoints: { app: 'pages/main.tsx' }, outdir: 'browser', minify: true, write: false,
  bundle: true, target: 'es2022', charset: 'utf8', legalComments: 'inline', metafile: true,
  loader: { '.woff2': 'file' }, assetNames: '[name]',
  define: { __RECORDING__: JSON.stringify(recording), __PREVIEWS__: JSON.stringify(previews), __FRAME__: JSON.stringify(frame), __WORKER__: JSON.stringify(worker) },
})
const files = {}
for (const path of Object.keys(compiled.metafile.inputs)) {
  if (!['<define:__PREVIEWS__>', '<define:__RECORDING__>'].includes(path) && !/^(pages\/|node_modules\/|src\/(Files\.tsx|types\.ts|files\.css|Lens\.tsx|Review\.tsx|reviewLanguage\.ts|metrics\.ts|review\.css)$)/.test(path)) {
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
if (files['app.js'].includes('/api/') || files['app.js'].includes('Authorization:')) throw Error('Unexpected API client')
files['index.html'] = Buffer.from(readFileSync('pages/index.html', 'utf8')
  .replace('__TRUSTED_FRAME_HASHES__', hashes)
  .replace('__STYLE__', security('app.css'))
  .replace('__APP__', security('app.js')))
process.stdout.write(JSON.stringify(Object.fromEntries(Object.entries(files).map(([k, bytes]) => [k, bytes.toString('base64')]))))
