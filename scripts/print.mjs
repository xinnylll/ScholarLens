import { chromium } from 'playwright'
import { pathToFileURL } from 'node:url'
const b = await chromium.launch({ channel: process.env.SL_BROWSER || 'chrome' })
const p = await b.newPage({ viewport: { width: 1360, height: 780 } })
await p.goto(pathToFileURL('docs/architecture.html').href)
await p.pdf({ path: 'docs/architecture.pdf', preferCSSPageSize: true, printBackground: true })
await p.screenshot({ path: '.local/shots/architecture.png' })
await b.close()
