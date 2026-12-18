import { useEffect, useState } from 'react'
import { ArrowLeft, Download, FileJson, FileSpreadsheet, MousePointer2, X } from 'lucide-react'
import { Lens } from '../src/Lens'
import { count } from '../src/types'
import type { Selection } from '../src/types'
import type { Result } from './client'
import { AgentNotes } from './Agents'
import { Figure } from './figure'
import { samples } from './examples'

declare const __FILE_RUNS__: { release:string; files:Record<string,Record<'source'|'html'|'json',string>> }

const {release, files} = __FILE_RUNS__
const base = './file-runs/' + release + '/'
const prefix = '#file-run/'
export function fileRunFor(hash:string) {
  const name = hash.slice(prefix.length)
  return hash.startsWith(prefix) && Object.hasOwn(files, name) ? name : null
}

async function verified(path:string, hash:string, signal:AbortSignal) {
  const response = await fetch(path + '?v=' + hash.slice(0,16), {
    signal, credentials:'omit', redirect:'error', referrerPolicy:'no-referrer'
  })
  if (!response.ok) throw Error()
  const body = await response.arrayBuffer()
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', body))
  if (Array.from(digest, b=>b.toString(16).padStart(2,'0')).join('') !== hash) throw Error()
  return body
}

function Exports({name,source}:{name:string;source:string}) {
  const [failed, report] = useState(false)
  const [busy, saving] = useState(false)
  const [stop] = useState(()=>new AbortController())
  useEffect(()=>()=>stop.abort(),[stop])
  async function save(kind:'source'|'html'|'json') {
    if (busy) return
    saving(true)
    report(false)
    const input = kind==='source'
    const filename = input ? source : 'ScholarLens-'+name+'.'+kind
    const path = input ? './browser/examples/'+source : base+name+'.'+kind
    try {
      const bytes = await verified(path, files[name][kind], stop.signal)
      stop.signal.throwIfAborted()
      const link = document.createElement('a')
      link.href = URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'}))
      link.download = filename
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),30000)
    } catch {
      if (!stop.signal.aborted) report(true)
    } finally { saving(false) }
  }
  return <div className="runDownloads">
    <button disabled={busy} onClick={()=>save('source')}><FileSpreadsheet/> Source file</button>
    <button disabled={busy} onClick={()=>save('html')}><Download/> Interactive HTML</button>
    <button disabled={busy} onClick={()=>save('json')}><FileJson/> Analysis record</button>
    {failed && <p role="alert">Could not verify this download. Try again.</p>}
  </div>
}

// This component has no analysis engine, provider client, or file workspace.
export function FileReplay({name}:{name:string}) {
  const [study, show] = useState<Result>()
  const [error, failed] = useState(false)
  const [selection, select] = useState<Selection>({})
  useEffect(()=>{
    document.documentElement.lang = 'en'
    document.title = 'ScholarLens · Recorded file analysis'
    const request = new AbortController()
    verified(base + name + '.json', files[name].json, request.signal)
      .then(body=>show(JSON.parse(new TextDecoder().decode(body))))
      .catch(()=>{ if (!request.signal.aborted) failed(true) })
    return ()=>request.abort()
  },[name])
  const positions = new Set<number>()
  if (study) {
    for (const [table, ids] of Object.entries(selection)) {
      for (const id of ids) {
        for (const row of study.file.members[table]?.[id] ?? []) positions.add(study.file.positions[row])
      }
    }
  }
  const refs = [...positions].sort((a,b)=>a-b)
  return <>
    <header className="pageHead"><div className="bar">
      <a className="brand" href="#live"><Lens/>ScholarLens</a>
      <span className="edition">Recorded file analysis</span>
      <nav aria-label="Return"><a href="#live"><ArrowLeft/> File explorer</a></nav>
    </div></header>
    <main className="result fileReplay">
      <nav className="runLinks" aria-label="Recorded file analyses">
        {samples.map(({file,label})=>{
          const id = file.split('.')[1]
          return <a href={prefix+id} key={id} aria-current={id===name?'page':undefined}>
            <b>{id.toUpperCase()}</b>{label}
          </a>
        })}
      </nav>
      {error ? <p className="hostNotice" role="alert">The saved record could not be loaded or verified. Reload to try again.</p>
        : !study ? <p role="status">Checking the saved record…</p>
        : <div className="workbench">
          <section className="plot" aria-labelledby="replay-title">
            <div className="plotHead">
              <div>
                <p className="kicker"><span className="agentBadge">Recorded · {study.model}</span> · {study.file.method}</p>
                <h1 id="replay-title">{study.title}</h1>
              </div>
            </div>
            <div className="chartArea"><Figure study={study} selection={selection} select={select}/></div>
            <div className="plotFoot">
              {count(selection)>0 ? <>
                <b>{count(selection)} selected · {refs.length} source {refs.length===1?'row':'rows'}</b>
                <button className="subtle" onClick={()=>select({})}><X/> Clear</button>
              </> : <span><MousePointer2/> Select a mark to see its source rows</span>}
            </div>
            {!!refs.length && <div className="rowRefs" aria-live="polite">
              <strong>Source positions</strong> {refs.join(', ')}
            </div>}
            <Exports name={name} source={study.file.name}/>
          </section>
          <aside className="findings" aria-label="Recorded analysis details">
            <h2>Result</h2>
            <p className="finding">{study.caption}</p>
            <p className="method">{study.file.facts.used} of {study.file.facts.scope} rows used · {study.checks.marks} marks</p>
            <AgentNotes study={study} select={select} recorded/>
            <p className="method">{study.method}</p>
            <p className="method">This replay uses a saved public example. Interacting with it makes no model calls.</p>
          </aside>
        </div>}
    </main>
  </>
}
