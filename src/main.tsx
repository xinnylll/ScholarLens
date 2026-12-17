import React, { useEffect, useMemo, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Activity,
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  Braces,
  Check,
  ChevronDown,
  ChevronRight,
  Columns2,
  Database,
  Download,
  Expand,
  History,
  Link2,
  LoaderCircle,
  MessageSquareText,
  Minimize2,
  MousePointer2,
  Plus,
  RotateCcw,
  Sparkles,
  Square,
  Table2,
  Undo2,
  X,
  FileCode2,
  Layers,
  ChartNoAxesCombined,
  Network,
} from 'lucide-react'
import { Inspect } from './Inspect'
import { Figure } from './Figure'
import { get, count, entries, label, saveFile } from './types'
import type { Study, Step, Info, Selection } from './types'
import '@fontsource-variable/manrope'
import '@fontsource-variable/source-sans-3'
import { Comparison } from './Review'
import { sameRows } from './metrics'
import './style.css'
import './review.css'
function Lens() {
  return (
    <svg viewBox="0 0 40 40" aria-hidden="true" className="lens">
      <g fill="none" strokeWidth="2.5">
        <ellipse cx="19" cy="20" rx="17" ry="9" transform="rotate(-43 19 20)" stroke="#048779" />
        <ellipse cx="19" cy="20" rx="17" ry="9" transform="rotate(43 19 20)" stroke="#173956" />
      </g>
      <circle cx="19" cy="20" r="4" fill="#0fa899" />
      <circle cx="32" cy="9" r="4" fill="#0fa899" stroke="white" strokeWidth="1.5" />
    </svg>
  )
}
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
  const [pending, setPending] = useState('')
  const job = useRef(''),
    input = useRef<HTMLTextAreaElement>(null),
    turn = useRef(0)
  async function open(id?: string) {
    if (job.current) return
    const stamp = ++turn.current
    setError('')
    setDrawer('')
    setMenu(false)
    setChat(false)
    setCompare(false)
    setSteps([])
    setSel({})
    setOther({})
    setPending('')
    const a = id ? await version(id) : undefined
    const b = a?.parent ? await version(a.parent) : undefined
    if (stamp !== turn.current) return
    expand(false)
    setV(a)
    setPrior(b)
    setOther(a?.selection || {})
    localStorage.setItem('analysis', id || '')
  }
  async function load(first = false) {
    const i = await get<Info>('/api/start')
    setInfo(i)
    if (first) {
      const id = localStorage.getItem('analysis')
      await open(
        id === ''
          ? ''
          : i.runs.find((r) => r.id === id)?.id ||
              i.runs.filter((r) => !r.archived).sort((a, b) => b.created - a.created)[0]?.id,
      )
    }
  }
  useEffect(() => {
    load(true).catch((e) => setError(e.message))
    const esc = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setDrawer('')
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
    if (pending !== 'Update linked view') setDraft(pending)
    setPending('')
    setError('Stopped. Your previous result is unchanged.')
  }
  async function run(linked = false, s: Selection = {}) {
    if (job.current || (!linked && (!draft.trim() || !info?.config.live))) return
    const key = crypto.randomUUID()
    job.current = key
    const question = linked ? 'Update linked view' : draft.trim()
    setPending(question)
    setBusy(key)
    setSteps([])
    setError('')
    if (!linked) setDraft('')
    try {
      const r = await post('analyze', {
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
        if (linked) setOther(v?.selection || {})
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
  const d = info.dataset,
    last = steps[steps.length - 1]
  const n = count(sel),
    examples = info.runs
      .filter((x) => x.example && !x.archived)
      .sort((a, b) => a.created - b.created)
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
    <div className={'layout ' + (full ? 'full ' : '') + (chat ? 'showchat' : '')}>
      <header>
        <div className="brand">
          <Lens />
          ScholarLens
        </div>
        <button className="source" onClick={() => setDrawer('Data source')}>
          <Database />
          <span>
            OpenAlex <span className="quiet"> / </span> IEEE TVCG
          </span>
          <ChevronDown />
        </button>
        <div className="spacer" />
        <span className={'model ' + (!info.config.live ? 'offline' : '')}>
          <i />
          {info.config.live ? info.config.model : 'Live unavailable'}
        </span>
        <button className="hist" onClick={() => setDrawer('History')}>
          <History /> History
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
            <strong>Research chat</strong>
            <button
              title="Start a new analysis"
              disabled={!!busy}
              onClick={() => {
                open()
                setFull(false)
                setDraft('')
                setChat(true)
                setTimeout(() => input.current?.focus(), 100)
              }}
            >
              <Plus /> New
            </button>
          </div>
          <div className="dialogue" key={v?.id}>
            {v && (
              <>
                <div className="you">
                  <div className="who">{v.mock ? 'Mock question' : v.example ? 'Recorded question' : 'You'}</div>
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
                  <div className="assistant">
                    <span className="spark">
                      <Sparkles />
                    </span>
                    ScholarLens
                  </div>
                  <p>{v.caption}</p>
                  <button className="trace" onClick={() => setDrawer('Activity')}>
                    <Check /> {v.history.length} steps <b>·</b>{' '}
                    {Math.round(v.history.at(-1)?.seconds || 0)}s <ChevronRight />
                  </button>
                </div>
              </>
            )}
            {!v && (
              <div className="hello">
                <div className="spark">
                  <Sparkles />
                </div>
                <h2>What would you like to explore?</h2>
                <p>
                  Ask a question about publications, people or institutions in this collection.
                  Select marks on a figure to narrow your next question.
                </p>
              </div>
            )}
            {!busy && examples.length > 0 && (
              <section className="examples">
                <div className="minihead">
                  <BookOpen />
                  Recorded studies
                </div>
                {examples.map((ex, i) => (
                  <button
                    key={ex.id}
                    className={v?.id === ex.id ? 'example active' : 'example'}
                    onClick={() => open(ex.id)}
                  >
                    <span>{i + 1}</span>
                    <span>{ex.title}</span>
                    <ChevronRight />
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
                </p>
              </div>
            )}
            {n > 0 && (
              <div className="selected">
                <button onClick={() => setDrawer('Evidence')}>
                  <MousePointer2 />
                  <span>
                    {n === 1 ? desc || 'One record' : n + ' records'}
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
                maxLength={2500}
                placeholder={
                  n
                    ? 'Ask about your selection…'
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
                  {busy ? 'Running' : info.config.live ? 'Enter to send' : 'Configure a key to ask'}
                </span>
                <button
                  aria-label={busy ? 'Cancel' : 'Send question'}
                  className="send"
                  disabled={!busy && (!draft.trim() || !info.config.live)}
                  onClick={() => (busy ? stop() : run())}
                >
                  {busy ? <Square /> : <ArrowUp />}
                </button>
              </div>
            </div>
            <div className="sidenote">Verify AI results against the source data.</div>
          </div>
        </section>
        <section className="workspace" onClick={() => menu && setMenu(false)}>
          <div className="toolbar mainbar">
            {v && (
              <button
                className="icon"
                aria-label="Previous analysis"
                title="Previous analysis"
                disabled={!prior || !!busy}
                onClick={() => open(prior?.id)}
              >
                <Undo2 />
              </button>
            )}
            <span className="scope">
              {v
                ? v.linkedFrom
                  ? 'Linked update'
                  : v.mock
                    ? 'Mock study'
                    : v.example
                      ? 'Recorded study'
                      : v.calls
                        ? 'Live analysis'
                        : 'Linked update'
                : 'Collection overview'}
            </span>
            <span className="slice">{d.records.toLocaleString()} papers · 2019–2024</span>
            <div className="spacer" />
            {v && (
              <>
                <button
                  className={'icontext ' + (compare ? 'on' : '')}
                  title="Compare with previous view"
                  aria-label="Compare"
                  aria-pressed={compare}
                  disabled={!prior || !!busy}
                  onClick={toggleCompare}
                >
                  <Columns2 />
                  <span>Compare</span>
                </button>
                <button
                  className="icon"
                  title="Reset view"
                  aria-label="Reset view"
                  onClick={() => {
                    setRev(rev + 1)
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
                    <Download />
                    <span>Export</span>
                    <ChevronDown />
                  </button>
                  {menu && (
                    <div className="pop">
                      <a href={'/api/frame/' + v.id} download>
                        <FileCode2 />
                        Offline HTML
                      </a>
                      <button
                        onClick={() => saveFile('tables.json', JSON.stringify(v.tables, null, 2))}
                      >
                        <Table2 />
                        Data tables
                      </button>
                      <button onClick={() => saveFile('render.js', v.code)}>
                        <Braces />
                        Generated code
                      </button>
                      <button onClick={() => saveFile('study.json', JSON.stringify(v, null, 2))}>
                        <Layers />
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
                      <span key={k}>
                        <b>{t.length.toLocaleString()}</b> {label(k)}
                      </span>
                    ))}
                  <span>{v.model}</span>
                </div>
              </div>
              <div className={'figures ' + (compare && prior ? 'double' : '')}>
                {compare && prior && (
                  <div className="pane">
                    <div className="comparetitle">{prior.title}</div>
                    <Figure
                      v={prior}
                      selection={same ? sel : other}
                      onSelect={chooseOther}
                      revision={rev}
                    />
                  </div>
                )}
                <div className="pane">
                  {compare && (
                    <div className="comparetitle">
                      <Link2 />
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
              <div className="footbar">
                {n ? (
                  <button className="choice" onClick={() => setDrawer('Evidence')}>
                    <MousePointer2 />
                    {n} selected · View evidence
                    <ArrowUpRight />
                  </button>
                ) : (
                  <span className="hint">
                    <MousePointer2 />
                    Hover for details · Shift + click to select more
                  </span>
                )}{' '}
                {n > 0 && <button onClick={() => setSel({})}>Clear</button>}
                <div className="spacer" />
                <button onClick={() => setDrawer('Data')}>
                  <Table2 /> Data
                </button>
                <button onClick={() => setDrawer('Code')}>
                  <Braces /> Code
                </button>
                <button onClick={() => setDrawer('Activity')}>
                  {busy ? <LoaderCircle className="spin" /> : <Activity />} Activity
                </button>
              </div>
            </>
          ) : (
            <div className="welcome">
              <Lens />
              <h1>Explore the TVCG collection</h1>
              <p>
                {d.records.toLocaleString()} publications by {d.counts.authors.toLocaleString()}{' '}
                authors, indexed by OpenAlex.
              </p>
              <button className="secondary" onClick={() => setDrawer('Data source')}>
                <Database />
                Inspect dataset
              </button>
            </div>
          )}
          {busy && (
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
