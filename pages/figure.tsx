import { useEffect, useRef, useState } from 'react'
import type { Selection } from '../src/types'
import type { Viewport } from '../src/metrics'
import type { Draft, Result } from './client'

declare const __FRAME__: string
const failure = 'The interactive figure could not be checked. Try a different method or a smaller table.'

function documentFor(data: Result | Draft, token: string, verify = false) {
  const grammar = 'design' in data ? data.design.grammar : data.grammar
  const json = JSON.stringify({token, source: data.tables, relation: data.network, grammar, verify})
    .replaceAll('<', '\\u003c')
  // A callback keeps replacement expressions such as $& literal in user data.
  return __FRAME__.replace('__SL_FRAME_VALUES__', () => json)
}

function check(draft: Draft, width: number, height: number): Promise<Viewport> {
  return new Promise((resolve, reject) => {
    const token = crypto.randomUUID()
    const frame = document.createElement('iframe')
    frame.setAttribute('sandbox', 'allow-scripts')
    frame.setAttribute('aria-hidden', 'true')
    frame.tabIndex = -1
    frame.style.cssText = 'position:fixed;left:0;top:0;border:0;opacity:0;pointer-events:none;z-index:-100;'
    frame.width = String(width)
    frame.height = String(height)
    const timer = window.setTimeout(() => finish(), 18000)
    function finish(report?: Viewport) {
      clearTimeout(timer)
      window.removeEventListener('message', receive)
      frame.remove()
      if (report && report.width === width && report.height === height) resolve(report)
      else reject(new Error(failure))
    }
    function receive(e: MessageEvent) {
      if (e.source !== frame.contentWindow || e.data?.token !== token) return
      if (e.data.kind === 'ready') finish(e.data.payload)
      if (e.data.kind === 'error') finish()
    }
    window.addEventListener('message', receive)
    document.body.appendChild(frame)
    // Request layout before navigation. Otherwise the first draw can run with
    // a zero-area viewport while the parent is updating a previous result.
    const bounds = frame.getBoundingClientRect()
    if (!bounds.width || !bounds.height) return finish()
    frame.srcdoc = documentFor(draft, token, true)
  })
}

export async function verify(draft: Draft) {
  const views = []
  // Sequential probes keep peak browser memory bounded on phones.
  for (const [width, height] of draft.sizes) views.push(await check(draft, width, height))
  return {id: draft.id, views}
}

export function Figure({study, selection, select}: {
  study: Result; selection: Selection; select: (value: Selection) => void
}) {
  const ref = useRef<HTMLIFrameElement>(null)
  const [token] = useState(() => crypto.randomUUID())
  const [error, setError] = useState(false)
  const latest = useRef(selection)
  latest.current = selection
  function highlight() {
    ref.current?.contentWindow?.postMessage({token, kind: 'highlight', payload: latest.current}, '*')
  }
  useEffect(() => {
    const frame = ref.current!
    function receive(e: MessageEvent) {
      if (e.source !== frame.contentWindow || e.data?.token !== token) return
      if (e.data.kind === 'selection') select(e.data.payload)
      if (e.data.kind === 'ready') highlight()
      if (e.data.kind === 'error') setError(true)
    }
    window.addEventListener('message', receive)
    frame.srcdoc = documentFor(study, token)
    return () => window.removeEventListener('message', receive)
  }, [study, token, select])
  useEffect(highlight, [selection])
  return <>
    <iframe ref={ref} title="Interactive figure" className="figure" sandbox="allow-scripts" />
    {error && <p role="alert">Rendering was interrupted. Reopen this figure in History.</p>}
  </>
}

export function download(study: Result, format: 'html' | 'json') {
  let content: string
  if (format === 'html') {
    const doc = document.implementation.createHTMLDocument(study.title)
    const csp = doc.createElement('meta')
    csp.httpEquiv = 'Content-Security-Policy'
    csp.content = "default-src 'none'; style-src 'unsafe-inline'; frame-src 'self'; script-src 'unsafe-inline'; connect-src 'none'; base-uri 'none'; form-action 'none'"
    const charset = doc.createElement('meta')
    charset.setAttribute('charset', 'utf-8')
    doc.head.prepend(charset, csp)
    const viewport = doc.createElement('meta')
    viewport.name = 'viewport'
    viewport.content = 'width=device-width, initial-scale=1'
    doc.head.append(viewport)
    doc.body.style.cssText = 'margin:20px auto;padding:0 20px;max-width:1300px;font:16px/1.5 system-ui;color:#132e46'
    const text = (tag: string, value: string) => {
      const el = doc.createElement(tag)
      el.textContent = value
      doc.body.append(el)
    }
    text('small', 'ScholarLens  /  ' + study.file.method + '  /  ' + study.scope)
    text('h1', study.title)
    text('p', study.caption)
    const frame = doc.createElement('iframe')
    frame.title = 'Interactive figure'
    frame.setAttribute('sandbox', 'allow-scripts')
    frame.style.cssText = 'display:block;width:100%;height:max(480px,70vh);border:0'
    frame.srcdoc = documentFor(study, crypto.randomUUID())
    doc.body.append(frame)
    text('p', study.method)
    for (const note of study.file.warnings) text('p', note)
    text('small', 'Source SHA-256 · ' + study.file.digest)
    content = '<!doctype html>' + doc.documentElement.outerHTML
  } else {
    content = JSON.stringify(study, null, 2)
  }
  const url = URL.createObjectURL(new Blob([content], {type: format === 'html' ? 'text/html;charset=utf-8' : 'application/json'}))
  const a = document.createElement('a')
  a.href = url
  a.download = 'ScholarLens-' + study.fingerprint + '.' + format
  a.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 30000)
}
