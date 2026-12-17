import { useEffect, useRef, useState } from 'react'
import {
  ArrowRight, ArrowUpRight, Braces, Check, ChevronRight, CircleAlert, Database,
  Download, FileUp, Github, History, LayoutDashboard, Maximize2, MousePointer2, RotateCw,
} from 'lucide-react'
import { Lens } from '../src/Lens'
import type { Study, Design } from '../src/types'
import { Comparison, EvidenceMetrics } from '../src/Review'
import { sameRows } from '../src/metrics'
import type { Viewport, Checks } from '../src/metrics'
import '../src/review.css'
import './recorded.css'

type AuditView = Viewport & {
  bindings: NonNullable<Viewport['bindings']>
  layout: {label_overlap:number; clipped:number}
  issues: string[]
}
type RecordDoc = Omit<Study, 'checks' | 'design'> & {design: Design; card?: {name:string}; candidates: {id:string; name:string}[]
  measurements: {op:string;seed?:number;method:string}[]; checks: Omit<Checks, 'views'> & {views:AuditView[]}}
type Attempt = {turn:number;attempt:number;status:string;calls:number;tokens:number;model:string
  revision:string;reason?:string;repairs:{stage:string;error:string}[]}
type RecordIndex = {
  path:string; files:Record<string,string>; requests:number; reported_tokens:number
  unknown_usage:number; turns:number[]; attempts:Attempt[]
  notes:{title:string;label:string;question:string;guide:string;reading:string}[]
}
type Selected = [string,number][]
declare const __RECORDING__: RecordIndex
const index = __RECORDING__
const root = './agent-runs/' + index.path + '/'
const url = (path:string) => root + path + '?v=' + index.files[path].slice(0,16)
const format = (n:number) => n.toLocaleString('en-US')
const tabs = [
  {label:'Figure', Icon:LayoutDashboard}, {label:'Data & SQL', Icon:Database},
  {label:'Code', Icon:Braces}, {label:'Activity', Icon:History},
] as const

async function loadTurn(turn:number, signal:AbortSignal):Promise<RecordDoc> {
  const file = 'q' + turn + '.json'
  const request=await fetch(url(file),{signal,credentials:'omit',redirect:'error'})
  if(!request.ok) throw Error('Recording unavailable')
  const raw=await request.arrayBuffer()
  const hash=await crypto.subtle.digest('SHA-256',raw)
  if (Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('')!==index.files[file])
    throw Error('Mismatched recording')
  return JSON.parse(new TextDecoder().decode(raw))
}

function Rows({doc, selected}:{doc:RecordDoc;selected:Selected}) {
  const [table, choose] = useState(selected[0]?.[0] ?? Object.keys(doc.tables)[0])
  const [page, move] = useState(0)
  const data=doc.tables[table]
  const keys=Object.keys(data[0])
  const highlighted = new Set(selected.filter(([k])=>k===table).map(([,i])=>i))
  const ids = highlighted.size ? Array.from(highlighted) : data.map((_,i)=>i)
  const slice = ids.slice(page*10,page*10+10)
  return <div className="recordBody">
    <h3>Source tables</h3>
    <div className="tableControls">
      <select aria-label="Source table" value={table} onChange={e=>{choose(e.target.value);move(0)}}>
        {Object.entries(doc.tables).map(([k,v])=><option key={k} value={k}>{k} ({v.length})</option>)}
      </select>
      <span>{highlighted.size ? 'Selected rows' : 'All rows'} · {page*10+1}–{page*10+slice.length} of {ids.length}</span>
      {ids.length>10 && <><button disabled={!page} onClick={()=>move(page-1)}>Previous</button>
        <button disabled={(page+1)*10>=ids.length} onClick={()=>move(page+1)}>Next</button></>}
    </div>
    <div className="savedTable" tabIndex={0} role="region" aria-label="Recorded source rows">
      <table><thead><tr><th>Index</th>{keys.map(k=><th key={k}>{k}</th>)}</tr></thead>
        <tbody>{slice.map(i=><tr key={i}><th scope="row">{i}</th>{keys.map(k=>{
          const value = String(data[i][k] ?? '—')
          return <td key={k}>{value.length>80 ?
            <details><summary>View full value</summary><div>{value}</div></details> : value}</td>
        })}</tr>)}</tbody>
      </table>
    </div>
    <h3>{doc.parent && !Object.keys(doc.queries).length ? 'Reused rows' : 'Read-only SQL'}</h3>
    {Object.entries(doc.queries).map(([k,v])=><details key={k} open>
      <summary>{k}</summary><pre>{v}</pre></details>)}
    {!Object.keys(doc.queries).length && <p>The earlier result is reused in full. No new query ran.</p>}
    <p>Table fingerprint <code>{doc.fingerprint}</code></p>
    <h3>Method recorded by the Analyst</h3><p lang="zh">{doc.method}</p>
  </div>
}

function Activity({doc,turn}:{doc:RecordDoc;turn:number}) {
  const attempts = index.attempts.filter(a=>a.turn===turn)
  return <div className="recordBody activityLog">
    <h3>Planner · Design choice</h3>
    <p lang="zh">{doc.design.rationale}</p>
    <ul>{doc.design.options.map(option=><li key={option.name} lang="zh">
      <b>{option.name}</b> {option.basis} {option.rejection || <span className="chosen"><Check/> Selected</span>}
    </li>)}</ul>
    <details><summary>Retrieved techniques</summary>
      <ol>{doc.candidates.map(c=><li key={c.id}>{c.name}</li>)}</ol>
    </details>
    <h3>Analyst · {Object.keys(doc.queries).length ? 'Computation' : 'Reuse'}</h3>
    {doc.measurements.map(m=><p key={m.op}><code>{m.op}</code> {m.method}{m.seed!=null && ' Seed '+m.seed+'.'}</p>)}
    {!Object.keys(doc.queries).length && <p>The table fingerprint matches the previous turn.</p>}
    <h3>Visualization · Generated program</h3>
    <p>{doc.card?.name ?? doc.design.selected} · {doc.design.marks.map(m=>m.table+' → '+m.tag).join(' · ')}</p>
    <p lang="zh">{doc.algorithm}</p>
    <h3>Verifier · Browser checks</h3>
    <div className="savedTable"><table>
      <thead><tr><th>Viewport</th><th>Rows bound</th><th>Clipped labels</th><th>Overlap</th><th>Flags</th></tr></thead>
      <tbody>{doc.checks.views.map(v=><tr key={v.width}>
        <th scope="row">{v.width} × {v.height}</th>
        <td>{v.bindings.map(x=>x.covered+'/'+x.total).join(' · ')}</td>
        <td>{v.layout.clipped}</td><td>{v.layout.label_overlap}</td><td>{v.issues.length}</td></tr>)}</tbody>
    </table></div>
    <details><summary>Inspect flags, metrics and encoding checks</summary>
      <EvidenceMetrics checks={doc.checks}/>
    </details>
    <p>These are geometric and interaction tests. No reader study was conducted.</p>
    <h3>Reviewer · Outcome</h3><p lang="zh">{doc.caption}</p>
    <h3>Attempts and repairs</h3>
    {attempts.map(a=><details key={a.attempt} open={a.status!=='rendered'||a.repairs.length>0}>
      <summary>Attempt {a.attempt} · {a.status} · {a.calls} requests</summary>
      {a.reason && <p>{a.reason}</p>}
      {a.repairs.map((r,i)=><p key={i}>{r.stage} · {r.error}</p>)}
      <p>Source revision <code>{a.revision.slice(0,10)}</code></p>
    </details>)}
    <details><summary>All events in the accepted run</summary>
      <ol>{doc.history.map((e,i)=><li key={i}><b>{e.seconds}s · {e.role} · {e.action}</b><p>{e.detail}</p></li>)}</ol>
    </details>
    <p><a href={url('receipts.json')} download="receipts.json">Request receipts <Download /></a>
    <a href={url('q'+turn+'.audit.json')} download>Independent audit <Download /></a></p>
  </div>
}

function Viewer({doc,turn}:{doc:RecordDoc;turn:number}) {
  const [tab, setTab] = useState(0)
  const [selected, select] = useState<Selected>([])
  const [broken, error] = useState(false)
  const [generation, restart] = useState(0)
  const frame = useRef<HTMLIFrameElement>(null)
  const stem = 'q' + turn
  useEffect(()=>{
    const receive=(e:MessageEvent)=>{
      if(e.source!==frame.current?.contentWindow||e.origin!=='null'||e.data?.type!=='recorded-view')return
      if(e.data.kind==='error')error(true)
      if(e.data.kind!=='selection'||!Array.isArray(e.data.rows)||e.data.rows.length>5)return
      const next:Selected=[]
      for(const row of e.data.rows) {
        if(!Array.isArray(row)||row.length!==2)return
        const [key,ids]=row
        if(typeof key!=='string'||!Object.hasOwn(doc.tables,key)||!Array.isArray(ids)||ids.length>doc.tables[key].length)return
        for(const i of ids) {
          if(!Number.isSafeInteger(i)||i<0||i>=doc.tables[key].length)return
          next.push([key,i])
        }
      }
      select(next)
    }
    window.addEventListener('message',receive)
    return ()=>window.removeEventListener('message',receive)
  },[doc])
  return <section className="recordViewer" aria-label="Recorded result">
    <div className="viewBar">
      <div role="group" aria-label="Inspect result">{tabs.map(({label,Icon},i)=>
        <button key={label} aria-pressed={tab===i} onClick={()=>setTab(i)}><Icon/>{label}</button>)}</div>
      <div className="viewExports">
        <a href={url(stem+'.html')} target="_blank" rel="noreferrer"
          title="Open full-size figure" aria-label="Open full-size figure"><Maximize2/></a>
        <a href={url(stem+'.html')} download={'ScholarLens-'+stem+'.html'} title="Download offline figure"
          aria-label="Download offline figure"><Download/><span>Offline HTML</span></a>
      </div>
    </div>
    <div className="viewPort">
      <div className={'savedFigure'+(tab!==0?' isAway':'')} inert={tab!==0}>
        {broken ? <p role="alert">Figure unavailable. Open the offline HTML to inspect this turn.</p> :
          <iframe key={generation} sandbox="allow-scripts" referrerPolicy="no-referrer" src={url(stem+'.embed.html')}
            ref={frame} title={'Recorded figure '+turn} />}
      </div>
      {tab===1 && <Rows doc={doc} selected={selected}/>}
      {tab===2 && <div className="recordBody"><h3>JavaScript from the Visualization agent</h3>
        <p>The host supplies verified tables, libraries and mark handlers to an isolated frame.</p>
        <pre className="rendererText">{doc.code}</pre></div>}
      {tab===3 && <Activity doc={doc} turn={turn}/>}
    </div>
    <div className="selectionStrip" aria-live="polite">
      {selected.length ? <button onClick={()=>setTab(1)}><Database/>{selected.length} selected · View rows<ChevronRight/></button> :
        <span><MousePointer2/> Select a mark to see its source row.</span>}
      <div className="recordActions">
        <button aria-label="Reset view" title="Reset view" onClick={()=>{
          select([]); error(false); setTab(0); restart(n=>n+1)
        }}><RotateCw/><span>Reset view</span></button>
        <a href={url(stem+'.json')} download title="Download full run"><Braces/> Run JSON</a>
      </div>
    </div>
  </section>
}

const directions = index.notes

// The same comparison code serves both the local app and this static reader.
// Load the exact parent only on a reuse turn, including deep links to a revision.
function Revision({doc,turn}:{doc:RecordDoc;turn:number}) {
  const [prior, setPrior] = useState<RecordDoc>()
  const [failed, setFailed] = useState(false)
  useEffect(()=>{
    const cancel=new AbortController()
    loadTurn(turn-1,cancel.signal).then(previous=>{
      if(cancel.signal.aborted)return
      if(previous.id!==doc.parent || !sameRows(previous,doc))throw Error('Mismatched earlier turn')
      setPrior(previous)
    }).catch(()=>{if(!cancel.signal.aborted)setFailed(true)})
    return ()=>cancel.abort()
  },[turn,doc])
  if(failed)return <p role="alert">Could not verify the original rows. Comparison unavailable.</p>
  if(!prior)return <p role="status">Checking the original rows…</p>
  return <section className="revision">
    <h2>Layout comparison <span>Turn {turn-1} → {turn} · Identical source rows</span></h2>
    <Comparison before={prior} after={doc} same={sameRows(prior,doc)}/>
  </section>
}

function Turn({turn,home}:{turn:number;home:string}) {
  const [doc, setDoc] = useState<RecordDoc>()
  const [failed, setFailed] = useState(false)
  const [retry, tryAgain] = useState(0)
  useEffect(()=>{
    const cancel = new AbortController()
    loadTurn(turn,cancel.signal).then(data=>{
      if(!cancel.signal.aborted)setDoc(data)
    }).catch(()=>{if(!cancel.signal.aborted)setFailed(true)})
    return ()=>cancel.abort()
  },[turn,retry])
  if(failed)return <div className="recordWait" role="alert"><CircleAlert/> The recorded result could not be verified.
    <button className="secondary" onClick={()=>{setFailed(false);tryAgain(retry+1)}}><RotateCw/> Try again</button></div>
  if(!doc)return <div className="recordWait" role="status">Opening the recording…</div>
  const next = turn<index.turns.length
  const note = directions[turn-1]
  const repairs=doc.trace?.filter(x=>x.node==='Repair').length ?? 0
  return <>
    <div className="recordIntro">
      <div><div className="recordMeta"><span>Recorded session</span><b>{doc.model}</b> · TVCG 2019–2024</div>
        <h1>{directions[turn-1].title}</h1></div>
      <div className="turnChange">
        {next ? <a href={'#turn-'+(turn+1)} className="primary">
          {turn===1?'See the follow-up':'See the revision'}<ArrowRight/></a> :
          <a href={home+'#run-it-locally'} rel="noreferrer" target="_blank" className="secondary">Run locally<ArrowUpRight/></a>}
      </div>
    </div>
    <div className="recordGrid">
      <aside className="conversation">
        <h2>Conversation</h2>
        <ol>{index.turns.map(n=><li key={n}>
          <a className="turnLink" href={'#turn-'+n} aria-current={turn===n?'step':undefined}>
            <span className="turnNumber">{String(n).padStart(2,'0')}</span>
            <span><b>{directions[n-1].label}</b><span className="turnText">{directions[n-1].question}</span></span>
          </a>
        </li>)}</ol>
        <p className="phoneQuestion">{directions[turn-1].question}</p>
        <details className="originalQ">
          <summary>Original question</summary><p lang="zh">{doc.question}</p>
        </details>
        <p className="playbackNote">Each turn uses its recorded selection. Ask new questions in the local app.</p>
        <p className="smallStat">Accepted run · {doc.calls} model calls · {repairs} {repairs===1?'repair':'repairs'}</p>
      </aside>
      <div className="figureColumn">
        <Viewer doc={doc} turn={turn}/>
        <div className="recFinding">
          <p className="guide"><MousePointer2/>{note.guide}</p>
          <div className="checked"><span><Check/> Independently checked</span>
            <a href={url('q'+turn+'.audit.json')} download>Audit JSON<Download/></a></div>
          <p className="reading">{note.reading}</p>
          <details><summary>Original reviewer caption</summary><p lang="zh">{doc.caption}</p></details>
        </div>
        {doc.parent && !Object.keys(doc.queries).length && <Revision doc={doc} turn={turn}/>}
      </div>
    </div>
  </>
}

export function Recorded({route,home}:{route:string;home:string}) {
  const number=Number(/^#turn-([0-9]+)$/.exec(route)?.[1])
  const turn = index.turns.includes(number) ? number : 1
  return <>
    <header className="pageHead sessionHead"><div className="bar">
      <a className="brand" href="#session"><Lens/>ScholarLens</a>
      <span className="edition">Multi-agent research</span>
      <nav aria-label="Workspaces">
        <a href={home} aria-label="GitHub repository" rel="noreferrer" target="_blank"><Github/><span>GitHub</span></a>
        <a className="secondary openFiles" href="#files"><FileUp/>Explore a file</a>
      </nav>
    </div></header>
    <main className="recordPage">
      <Turn turn={turn} key={turn} home={home}/>
      <footer className="recordFooter">
        <div><a href={home.replace('/tree/','/blob/')+'/docs/live-study.md'} target="_blank" rel="noreferrer">Study notes <ArrowUpRight/></a>
          <span>{index.requests} requests including failed attempts · {format(index.reported_tokens)} reported tokens</span></div>
        <a href="#files">CSV, Excel &amp; JSON · rule-based file explorer <ArrowRight/></a>
      </footer>
    </main>
  </>
}
