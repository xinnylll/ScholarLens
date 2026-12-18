import React, { useEffect, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowUp,
  ChevronDown,
  ChevronRight,
  Columns2,
  Database,
  Download,
  Expand,
  History,
  LoaderCircle,
  MessageSquareText,
  Minimize2,
  RotateCcw,
  Square,
  Undo2,
  X,
} from 'lucide-react'
import { Inspect } from './Inspect'
import { Figure } from './Figure'
import { LinkedRows } from './LinkedRows'
import { LiveRun, Suggestions } from './LiveRun'
import { FileOverview, FilePanel, UploadDialog, selectedRows, request as fileRequest } from './Files'
import { get, count, entries, label, saveFile } from './types'
import type { Study, Step, Info, Selection, FileJob } from './types'
import '@fontsource-variable/manrope'
import '@fontsource-variable/source-sans-3'
import { Comparison, PaneSplit } from './Review'
import { sameRows } from './metrics'
import './style.css'
import './review.css'
import './files.css'
import { Lens } from './Lens'
const version = (id: string) => get<Study>('/api/version/' + id)
function App() {
  const [info, setInfo] = useState<Info>(),
    [v, setV] = useState<Study>(),
    [prior, setPrior] = useState<Study>()
  const same = useMemo(() => sameRows(v, prior), [v, prior])
  const [sel, setSel] = useState<Selection>({}),
    [other, setOther] = useState<Selection>({})
  const [busy, setBusy] = useState(''),
    [error, setError] = useState(''),
    [draft, setDraft] = useState(''),
    [steps, setSteps] = useState<Step[]>([])
  const [drawer, setDrawer] = useState(''),
    [compare, setCompare] = useState(false),
    [rev, setRev] = useState(0),
    [full, setFull] = useState(false),
    [menu, setMenu] = useState(false),
    [chat, setChat] = useState(false)
  const [expanded, expand] = useState(false)
  const [browse, setBrowse] = useState(false)
  const [earlier, showEarlier] = useState(false)
  const [balance, setBalance] = useState(50)
  const [pending, setPending] = useState('')
  const [filePanel, setFilePanel] = useState<'' | 'upload' | 'settings' | 'rows' | 'excluded'>('')
  const [fileMessage, setFileMessage] = useState('')
  const fileRun = useRef(false)
  const job = useRef(''),
    input = useRef<HTMLTextAreaElement>(null),
    turn = useRef(0)
  async function open(id?: string) {
    if (job.current) return
    const stamp = ++turn.current
    setFilePanel('')
    setFileMessage('')
    setDraft('')
    setError('')
    setDrawer('')
    setMenu(false)
    setChat(false)
    setCompare(false)
    setBrowse(false)
    setBalance(50)
    setSteps([])
    setSel({})
    setOther({})
    setPending('')
    let a: Study | undefined, b: Study | undefined
    try {
      a = id ? await version(id) : undefined
      b = a?.parent ? await version(a.parent) : undefined
    } catch {
      if (stamp !== turn.current) return
      setError('This version is no longer available. Refresh or upload the file again.')
      if (id?.startsWith('file-')) {
        setFileMessage('This temporary study has expired. Upload the file again.')
        setFilePanel('upload')
        await load()
      }
      return
    }
    if (stamp !== turn.current) return
    expand(false)
    setV(a)
    if (a?.example) showEarlier(!a.edition)
    setPrior(b)
    setOther(a?.selection || {})
    localStorage.setItem('analysis', id || '')
  }
  async function load(first = false) {
    const i = await get<Info>('/api/start')
    setInfo(i)
    if (first) {
      if (i.files && new URLSearchParams(window.location.search).get('upload') === '1') {
        window.history.replaceState(null, '', window.location.pathname)
        await open()
        uploadDialog()
        return
      }
      const id = localStorage.getItem('analysis')
      await open(
        id === ''
          ? ''
          : i.runs.find((r) => r.id === id)?.id ||
              i.runs.find((r) => !r.archived && !r.example && !r.mock)?.id ||
              i.runs.find((r) => r.example && r.edition && !r.parent && !r.archived)?.id ||
              i.runs.find((r) => !r.archived)?.id,
      )
    }
  }
  useEffect(() => {
    load(true).catch((e) => setError(e.message))
    const esc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setDrawer('')
        setBrowse(false)
        setFull(false)
        setMenu(false)
        setChat(false)
      }
    }
    window.addEventListener('keydown', esc)
    return () => window.removeEventListener('keydown', esc)
  }, [])
  function post(path: string, data: object) {
    return fetch('/api/' + path, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-ScholarLens': info!.token },
      body: JSON.stringify(data),
    })
  }
  function stop() {
    if (!job.current) return
    post('stop', { key: job.current })
    job.current = ''
    setBusy('')
    setSteps([])
    if (!fileRun.current && pending !== 'Update linked view') setDraft(pending)
    setPending('')
    setError('Stopped. Your previous result is unchanged.')
  }
  function uploadDialog(message = '') {
    setFileMessage(message)
    setFilePanel('upload')
    setMenu(false)
    setDrawer('')
    setError('')
  }
  function analyzeFile(params: FileJob) {
    if (job.current) return
    setFilePanel('')
    setDrawer('')
    setChat(false)
    setDraft('')
    void run(false, {}, params)
  }
  function evidence() {
    if (v?.file) setFilePanel('rows')
    else setDrawer('Evidence')
  }
  async function run(linked = false, s: Selection = {}, file?: FileJob) {
    if (job.current || (!linked && !file && !draft.trim())) return
    if (v?.file && !file) {
      file = {
        uploadId: v.file.id, parent: v.id, question: draft.trim(),
        scope: count(sel) ? 'selected' : 'current', selection: sel,
        config: { method: 'auto', types: v.file.config.types },
      }
    }
    if (!linked && !file && !info?.config.live) return
    fileRun.current = !!file
    const key = crypto.randomUUID()
    job.current = key
    const question = file ? file.question || '' : linked ? 'Update linked view' : draft.trim()
    setPending(question || 'Analyzing local file')
    setBusy(key)
    setSteps([])
    setError('')
    if (!linked) setDraft('')
    try {
      const r = await post('analyze', file ? { ...file, key, question } : {
        key,
        question,
        selection: linked ? s : sel,
        parent: linked ? prior?.id : v?.id,
        linked: linked ? v?.id : null,
      })
      if (r.status === 429) throw Error('Two analyses are already running. Retry shortly.')
      if (!r.ok || !r.body) throw Error('Runner unavailable. Refresh and try again.')
      const stream = r.body.pipeThrough(new TextDecoderStream()).getReader()
      let buffer = ''
      while (job.current === key) {
        const { value, done } = await stream.read()
        if (job.current !== key) return
        if (done) throw Error('Analysis stopped before delivery.')
        buffer += value
        const lines = buffer.split('\n\n')
        buffer = lines.pop()!
        for (const line of lines) {
          const x = JSON.parse(line.slice(6))
          if (x.step) setSteps((t) => [...t, x.step])
          if (x.error) throw Error(x.error)
          if (x.result) {
            job.current = ''
            setBusy('')
            await load()
            await open(x.result)
            if (linked) setCompare(true)
            return
          }
        }
      }
    } catch (e: any) {
      if (job.current === key) {
        setError(e.message)
        setBusy('')
        job.current = ''
        setPending('')
        if (file) {
          if (!file.parent) uploadDialog(e.message)
          else {
            setDraft(question)
            setChat(true)
            setFull(false)
          }
        } else if (linked) setOther(v?.selection || {})
        else setDraft(question)
      }
    }
  }
  if (!info)
    return (
      <div className="loader">
        <Lens />
        {error || 'Opening workspace…'}
      </div>
    )
  const file = v?.file
  const d = info.dataset,
    last = steps[steps.length - 1]
  const n = count(sel),
    examples = info.runs
      .filter((x) => x.example && !x.archived)
      .sort((a, b) => a.created - b.created)
  const current = examples.filter((r) => r.edition)
  const archive = examples.filter((r) => !r.edition)
  const showArchive = earlier || !current.length
  const links = !!v && !!prior && /picked_/i.test(JSON.stringify(v.queries))
  const picked = v ? entries(sel, v.tables)[0] : undefined
  const idNames = new Map<string, string>()
  if (picked && v)
    for (const rows of Object.values(v.tables))
      for (const row of rows) {
        const name = Object.entries(row).find(([k]) => /(^|_)name$/i.test(k))?.[1]
        if (name)
          for (const x of Object.values(row))
            if (typeof x === 'string' && /^[A-Z][0-9]{6,}$/.test(x)) idNames.set(x, String(name))
      }
  const desc = picked
    ? (
        Object.values(picked)
          .map((x) => idNames.get(String(x)))
          .filter(Boolean)
          .join(' · ') ||
        Object.values(picked)
          .filter((x) => typeof x === 'string' && !/^[A-Z]\d+|^https?:|^\[|^\{/.test(x))
          .slice(0, 2)
          .join(' · ') ||
        Object.values(picked).slice(0, 1).join('')
      ).slice(0, 65)
    : ''
  function chooseOther(s: Selection) {
    if (same) {
      setSel(s)
      return
    }
    setOther(s)
    if (links && count(s) && !busy) run(true, s)
    else if (!links)
      setError(
        'These versions have no shared selection mapping. Open a version to explore its records.',
      )
    else if (!count(s)) setError('Selection cleared. The right view shows the last calculation.')
  }
  function toggleCompare() {
    setCompare(!compare)
    if (!compare) setFull(true)
    if (compare) setFull(false)
  }
  return (
    <div className={'layout ' + (full ? 'full ' : '') + (chat ? 'showchat ' : '') +
        (info.files ? 'fileEnabled ' : '') + (file ? 'fileMode' : '')}>
      <header>
        <div className="brand">
          <Lens />
          ScholarLens
        </div>
        <button className="source" aria-label={file?.name || 'OpenAlex / IEEE TVCG'} title={file?.name || 'Data source'}
          onClick={() => file ? setFilePanel('settings') : setDrawer('Data source')}>
          <Database className="sourceGlyph" aria-hidden />
          <span>{file ? file.name : <>OpenAlex <span className="quiet"> / </span> IEEE TVCG</>}</span>
          <ChevronDown />
        </button>
        <div className="spacer" />
        <span className="model">
          {file ? 'Local analysis' : info.config.live ? info.config.model : info.files ? 'Article chat offline' : 'Live unavailable'}
        </span>
        {info.files && <button className="uploadButton" disabled={!!busy} onClick={() => uploadDialog()} aria-label="Upload data">
          Upload<span> data</span>
        </button>}
        <button className="hist" aria-label="History" onClick={() => setDrawer('History')}>
          <History className="compactGlyph" aria-hidden /> History
        </button>
        <button
          className="icon mobile"
          aria-label="Conversation"
          onClick={() => {
            setChat(!chat)
            setFull(false)
          }}
        >
          <MessageSquareText />
        </button>
      </header>
      <main>
        <section className="sidebar">
          <div className="sidehead">
            <strong>{file ? 'File analysis' : 'Analysis'}</strong>
            <button
              title={file ? 'Return to article collection' : 'Start a new analysis'}
              disabled={!!busy}
              onClick={() => {
                open()
                setFull(false)
                setDraft('')
                setChat(true)
                setTimeout(() => input.current?.focus(), 100)
              }}
            >
              {file ? 'Articles' : 'New'}
            </button>
          </div>
          <div className="dialogue" key={v?.id}>
            {v && (
              <>
                <div className="you">
                  <div className="who">{file ? 'Local request' : v.mock ? 'Mock question' : 'Question'}</div>
                  <div className={expanded || v.question.length <= 190 ? '' : 'short'}>
                    {v.question}
                  </div>
                  {v.question.length > 190 && (
                    <button className="more" onClick={() => expand(!expanded)}>
                      {expanded ? 'Show less' : 'Full question'}
                      <ChevronDown />
                    </button>
                  )}
                </div>
                <div className="answer">
                  <div className="who">Finding</div>
                  <p>{v.caption}</p>
                  <button className="trace" onClick={() => setDrawer('Activity')}>
                    Run details <span>{v.history.length} steps in {Math.round(v.history.at(-1)?.seconds || 0)}s</span>
                    <ChevronRight aria-hidden />
                  </button>
                  {!busy && v.gate && <Suggestions gate={v.gate} edit={items=>{
                    const zh = /[\u4e00-\u9fff]/.test(v.question)
                    setDraft((zh ? '保留相同的数据、分析和交互，检查下列提示并优化可读性。'
                      : 'Keep the same data, analysis and interactions. Review these readability suggestions. ')+items)
                    setFull(false)
                    setChat(true)
                    window.setTimeout(()=>input.current?.focus(), 50)
                  }} />}
                </div>
              </>
            )}
            {!v && busy && <section aria-label="Run progress" className="runSteps">
              <h3>Run progress</h3>
              {steps.filter(s=>s.action!==last?.action).slice(-6).map((s,i)=>
                <p key={i}>{s.action}<small>{s.seconds}s</small></p>)}
            </section>}
            {!v && !busy && (
              <div className="hello">
                <p>Ask about papers, authors or institutions. Select a point in a figure to narrow your next question.</p>
              </div>
            )}
            {file && <FileOverview file={file} marks={n} edit={() => setFilePanel('settings')} rows={evidence} />}
            {!file && !busy && examples.length > 0 && (
              <section className="examples">
                <div className="minihead">
                  Recorded studies
                  {!!current.length && !!archive.length && (
                    <button className="switchStudies" onClick={()=>showEarlier(!earlier)}>
                      {earlier ? 'Latest recordings' : 'Earlier recordings'}
                    </button>
                  )}
                </div>
                {(showArchive ? archive : current).map((ex, i) => (
                  <button
                    key={ex.id}
                    className={v?.id === ex.id ? 'example active' : 'example'}
                    aria-current={v?.id === ex.id ? 'step' : undefined}
                    onClick={() => open(ex.id)}
                  >
                    <span>{i + 1}</span>
                    <span>{ex.title}</span>
                  </button>
                ))}
              </section>
            )}
          </div>
          <div className="composerWrap">
            {error && (
              <div className="warning" role="alert">
                {error}
                <button onClick={() => setError('')} aria-label="Dismiss">
                  <X />
                </button>
              </div>
            )}
            {busy && (
              <div className="progress" role="status">
                <small>{pending}</small>
                <button onClick={() => setDrawer('Activity')}>
                  <LoaderCircle className="spin" />
                  {last?.action || 'Starting…'}
                  <ChevronRight />
                </button>
                <p>
                  {last?.role || 'Workspace'} · {steps.length} steps
                  {last?.budget && <> · {last.budget.requests} requests</>}
                </p>
              </div>
            )}
            {n > 0 && (
              <div className="selected">
                <button onClick={evidence}>
                  <span>
                    {file ? selectedRows(file, sel).toLocaleString() + ' source rows' : n === 1 ? desc || 'One record' : n + ' records'}
                    <small>View evidence</small>
                  </span>
                </button>
                <button className="icon" onClick={() => setSel({})} aria-label="Clear selection">
                  <X />
                </button>
              </div>
            )}
            <div className="composer">
              <textarea
                ref={input}
                aria-label="Ask a question"
                disabled={!!busy}
                maxLength={file ? 600 : 2500}
                placeholder={
                  file ? n ? 'Try “distribution” on selected rows…' : 'Enter a method and field names…'
                    : n ? 'Ask about your selection…'
                    : v
                      ? 'Ask a follow-up question…'
                      : 'Ask about this dataset…'
                }
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                    e.preventDefault()
                    run()
                  }
                }}
              />
              <div>
                <span>
                  {busy ? 'Running' : file ? 'Local · keywords only' : info.config.live ? 'Enter to send' :
                    info.files ? 'File analysis works without a key' : 'Configure a key to ask'}
                </span>
                <button
                  aria-label={busy ? 'Cancel' : 'Send question'}
                  className="send"
                  disabled={!busy && (!draft.trim() || (!file && !info.config.live))}
                  onClick={() => (busy ? stop() : run())}
                >
                  {busy ? <Square /> : <ArrowUp />}
                </button>
              </div>
            </div>
            {file && <div className="sidenote">Check inferred fields and source rows before sharing.</div>}
          </div>
        </section>
        <section className="workspace" onClick={() => menu && setMenu(false)}>
          <div className="toolbar mainbar">
            {prior && (
              <button
                className="icon"
                aria-label="Previous analysis"
                title="Previous analysis"
                disabled={!!busy}
                onClick={() => open(prior.id)}
              >
                <Undo2 />
              </button>
            )}
            <span className="scope">
              {v
                ? file ? 'File study' : v.linkedFrom
                  ? 'Linked update'
                  : v.mock
                    ? 'Mock study'
                    : v.example
                      ? 'Recorded study'
                      : v.calls
                        ? 'Live analysis'
                        : 'Linked update'
                : busy ? 'Analysis in progress' : 'Collection overview'}
            </span>
            <span className="slice">{file ? file.fields.length + ' fields · ' + file.count.toLocaleString() + ' rows'
              : d.records.toLocaleString() + ' papers · 2019–2024'}</span>
            <div className="spacer" />
            {v && (
              <>
                {file && <button className="editFile" aria-label="Edit analysis" disabled={!!busy}
                  onClick={() => setFilePanel('settings')}><span>Edit analysis</span></button>}
                {compare && prior && <PaneSplit value={balance} change={setBalance}/>}
                {prior && (
                  <button
                    className={'icontext ' + (compare ? 'on' : '')}
                    title="Compare with previous view"
                    aria-label="Compare"
                    aria-pressed={compare}
                    disabled={!!busy}
                    onClick={toggleCompare}
                  >
                    <Columns2 className="compactGlyph" aria-hidden />
                    <span>Compare</span>
                  </button>
                )}
                <button
                  className="icon"
                  title="Reset view"
                  aria-label="Reset view"
                  onClick={() => {
                    setRev(rev + 1)
                    setBalance(50)
                    setBrowse(false)
                    setSel({})
                    setOther(v.selection)
                  }}
                >
                  <RotateCcw />
                </button>
                <button
                  className="icon"
                  aria-label="Focus mode"
                  title="Focus mode"
                  onClick={() => setFull(!full)}
                >
                  {full ? <Minimize2 /> : <Expand />}
                </button>
                <div className="export">
                  <button
                    className="primary"
                    aria-label="Export"
                    onClick={(e) => {
                      e.stopPropagation()
                      setMenu(!menu)
                    }}
                  >
                    <Download className="compactGlyph" aria-hidden />
                    <span>Export</span>
                    <ChevronDown />
                  </button>
                  {menu && (
                    <div className="pop">
                      <a href={'/api/frame/' + v.id} download>
                        Offline HTML
                      </a>
                      <button
                        onClick={() => saveFile('tables.json', JSON.stringify(v.tables, null, 2))}
                      >
                        Data tables
                      </button>
                      <button onClick={() => saveFile('render.js', v.code)}>
                        {file ? 'Renderer code' : 'Generated code'}
                      </button>
                      <button onClick={() => saveFile('study.json', JSON.stringify(v, null, 2))}>
                        Analysis record
                      </button>
                    </div>
                  )}
                </div>
              </>
            )}
          </div>
          {v ? (
            <>
              <div className="title">
                <h1>{v.title}</h1>
                <div className="measures">
                  {Object.entries(v.tables)
                    .filter(([key]) => v.checks.byTable?.[key])
                    .map(([k, t]) => (
                      <span key={k} title={k}>
                        <b>{t.length.toLocaleString()}</b> {label(k.replace(/([a-z])([A-Z])/g, '$1 $2'))}
                      </span>
                    ))}
                  {file ? <>
                    <span><b>{file.facts.used.toLocaleString()}</b> of {file.facts.scope.toLocaleString()} source rows</span>
                    <button className="rowsLink" onClick={() => setFilePanel(file.facts.excluded > 0 ? 'excluded' : 'rows')}>
                      {file.facts.excluded > 0 ? file.facts.excluded + ' excluded' : 'Source rows'}
                    </button>
                  </> : <span>{v.model}</span>}
                </div>
                {file && <button className="mobileFinding" onClick={() => setFilePanel('settings')}>{v.caption}</button>}
              </div>
              <div className={'figures ' + (compare && prior ? 'double' : '')}>
                {compare && prior && (
                  <div className="pane" style={{ flexGrow: balance }}>
                    <div className="comparetitle">{prior.title}</div>
                    <Figure
                      v={prior}
                      selection={same ? sel : other}
                      onSelect={chooseOther}
                      revision={rev}
                    />
                  </div>
                )}
                <div className="pane" style={{ flexGrow: compare && prior ? 100-balance : 1 }}>
                  {compare && (
                    <div className="comparetitle">
                      {same
                        ? 'Same data · linked selection'
                        : links
                          ? 'Linked query'
                          : 'Current version'}{' '}
                    </div>
                  )}
                  <Figure v={v} selection={sel} onSelect={setSel} revision={rev} />
                </div>
              </div>
              {compare && prior && (
                <Comparison key={v.id} before={prior} after={v} same={same} />
              )}
              {!file && browse && <LinkedRows key={v.id}
                tables={Object.fromEntries(Object.entries(v.tables)
                  .filter(([name])=>!v.checks.byTable || v.checks.byTable[name]))}
                selection={sel} select={setSel} />}
              <div className="footbar">
                {n ? (
                  <button className="choice" onClick={evidence}>
                    {file ? selectedRows(file, sel).toLocaleString() + ' rows · Inspect' : n + ' selected · View evidence'}
                  </button>
                ) : (
                  <span className="hint">
                    {file ? 'Click a mark or drag across a group' : 'Hover for details · Shift + click to select more'}
                  </span>
                )}{' '}
                {n > 0 && <button onClick={() => setSel({})}>Clear</button>}
                <div className="spacer" />
                {!file && <button className="rowsToggle" aria-pressed={browse}
                  title="Filter and locate source rows in the chart" onClick={()=>setBrowse(!browse)}>
                  Filter
                </button>}
                <button onClick={() => setDrawer('Data')}>
                  Data
                </button>
                <button onClick={() => setDrawer('Code')}>
                  Code
                </button>
                <button onClick={() => setDrawer('Activity')}>
                  {busy && <LoaderCircle className="spin" />} Activity
                </button>
              </div>
            </>
          ) : (
            busy && !fileRun.current ?
              <LiveRun steps={steps} question={pending} inspect={()=>setDrawer('Activity')} cancel={stop} />
            : <div className="welcome">
              <section className="collection">
                <h1>IEEE TVCG publications</h1>
                <p>OpenAlex indexes {d.records.toLocaleString()} papers by {d.counts.authors.toLocaleString()} authors in this collection.</p>
                <table aria-label="Papers by publication year">
                  <thead><tr>{d.years.map(([year]) => <th key={year} scope="col">{year}</th>)}</tr></thead>
                  <tbody><tr>{d.years.map(([year, papers]) => <td key={year}>{papers.toLocaleString()}</td>)}</tr></tbody>
                </table>
                <div>
                  <button className="secondary" onClick={() => setDrawer('Data source')}>Inspect dataset</button>
                  {info.files && <button onClick={() => uploadDialog()}>Offline demo · CSV, Excel or JSON</button>}
                </div>
              </section>
            </div>
          )}
          {busy && (v || fileRun.current) && (
            <div className="running">
              <button onClick={() => setDrawer('Activity')}>
                <LoaderCircle className="spin" />
                {last?.action || 'Starting…'}
              </button>
              <button onClick={stop}>Cancel</button>
            </div>
          )}
        </section>
      </main>
      {filePanel === 'upload' && info.files && (
        <UploadDialog info={info} message={fileMessage} close={() => setFilePanel('')} analyze={analyzeFile}
          open={open} reload={load} discard={async id => {
            await load()
            if (id === file?.id) { await open(); setFull(false); setFilePanel('upload') }
          }} />
      )}
      {file && v && (filePanel === 'settings' || filePanel === 'rows' || filePanel === 'excluded') && (
        <FilePanel query={(path, data) => fileRequest(info, path, data)} study={v} selection={sel} startRows={filePanel !== 'settings'} excluded={filePanel === 'excluded'}
          close={() => setFilePanel('')} analyze={analyzeFile} locate={s => {
            setSel(s); setFilePanel(''); setChat(false)
          }} />
      )}
      {drawer && (
        <Inspect
          type={drawer}
          close={() => setDrawer('')}
          info={info}
          stud={v}
          select={sel}
          onPick={setSel}
          steps={steps}
          open={open}
        />
      )}
    </div>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
