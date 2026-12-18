import { createServer } from 'node:http'
import { readFileSync } from 'node:fs'
import { once } from 'node:events'
import { extname, join } from 'node:path'
import { chromium } from 'playwright'

export const prefix = '/ScholarLens/'
export const production = 'https://xinnylll.github.io' + prefix
export const artifacts = '.local/pages-tests'
export const manifest = JSON.parse(readFileSync('docs/browser/manifest.json', 'utf8'))
export const recordedPath = 'agent-runs/v4-20261218/'
export const recording = JSON.parse(readFileSync('docs/'+recordedPath+'manifest.json','utf8'))
export const fileRuns = 'file-runs/sol-v1/'
export const fileManifest = JSON.parse(readFileSync('docs/'+fileRuns+'manifest.json','utf8'))
export const currentPath = 'verified/v5-20261219/'
export const current = JSON.parse(readFileSync('docs/'+currentPath+'manifest.json','utf8'))
export const files = new Set([currentPath+'manifest.json',...Object.keys(current.files).map(n=>currentPath+n),
  fileRuns+'manifest.json',
  ...Object.keys(fileManifest.files).flatMap(k => [fileRuns+k+'.html', fileRuns+k+'.json']),
  recordedPath+'manifest.json',...Object.keys(recording.files).map(n=>recordedPath+n),
  'index.html','third-party.md','browser/manifest.json','results/v4-geometry.json',
  ...['q2.png','receipts.json'].map(n=>'agent-runs/'+recording.inherited.release+'/'+n),
  ...Object.keys(manifest).map(name => 'browser/' + name)])
const types = {'.png':'image/png', '.js': 'text/javascript', '.html': 'text/html', '.css': 'text/css', '.json': 'application/json',
  '.wasm': 'application/wasm', '.zip': 'application/zip', '.woff2': 'font/woff2'}

export async function session(live, act, {hasTouch=false}={}) {
  let server, browser
  try {
    let baseURL = production
    if (!live) {
      server = createServer((req, res) => {
        const pathname = new URL(req.url,'http://127.0.0.1/').pathname
        const name = pathname.slice(prefix.length) || 'index.html'
        if (!pathname.startsWith(prefix) || req.method !== 'GET' || !files.has(name)) {
          res.writeHead(404); res.end()
          return
        }
        const content = readFileSync(join('docs',name))
        res.writeHead(200, {'content-type': types[extname(name)] || 'application/octet-stream',
          'content-length': content.length, 'cache-control': 'public, max-age=600'})
        res.end(content)
      })
      server.listen(0, '127.0.0.1')
      await once(server, 'listening')
      baseURL = 'http://127.0.0.1:' + server.address().port + prefix
    }
    browser = await chromium.launch({channel:process.env.SL_BROWSER || 'chrome', headless:true})
    const context = await browser.newContext({baseURL, hasTouch, viewport:{width:1440, height:900},
      acceptDownloads:true})
    const page = await context.newPage()
    page.setDefaultTimeout(15000)
    await act(page, context, baseURL)
  } finally {
    await browser?.close()
    server?.closeAllConnections()
    server?.close()
  }
}
