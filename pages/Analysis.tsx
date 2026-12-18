import { useEffect, useState } from 'react'
import {
  ArrowUp, ArrowLeft, CheckCircle2, ChevronDown, Download, FileSpreadsheet,
  Fullscreen, Minimize2, MousePointer2, SlidersHorizontal, Table2, X,
} from 'lucide-react'
import { FilePanel, selectedRows } from '../src/Files'
import type { FileQuery } from '../src/Files'
import { count } from '../src/types'
import type { FileJob, Selection } from '../src/types'
import type { Result } from './client'
import { AgentNotes } from './Agents'
import { previewOnly } from './live'
import { Figure } from './figure'

export type ViewActions = {
  study: Result; back: () => void; analyze: (job: FileJob) => void
  query: FileQuery; exportFile: () => void; requestAI: (job: FileJob) => void
}
const num = (n: number) => n.toLocaleString('en-US')
const rowsText = (n: number) => num(n) + (n === 1 ? ' row' : ' rows')

export function Analysis({study, back, analyze, query, exportFile, requestAI}: ViewActions) {
  const {file} = study, {facts} = file
  const [selection, select] = useState<Selection>({})
  const [panel, show] = useState<'methods' | 'rows' | 'excluded' | ''>('')
  const [full, expand] = useState(false)
  const [question, ask] = useState('')
  const [live, useAgents] = useState(!!study.agents)
  const marks = count(selection)
  const picked = selectedRows(file, selection)
  useEffect(() => {
    function escape(e: KeyboardEvent) {
      if (e.key === 'Escape' && !document.querySelector('dialog[open]')) expand(false)
    }
    document.addEventListener('keydown', escape)
    return () => document.removeEventListener('keydown', escape)
  }, [])
  return <main className={'result' + (full ? ' expanded' : '')}>
    <div className="resultTools">
      <button onClick={back} className="back"><ArrowLeft /> New file</button>
      <div className="fileTrail" title={file.name}><FileSpreadsheet /><span>{file.name}</span>
        {file.sheet && <span> / {file.sheet}</span>}</div>
      <div className="tools">
        <button className="secondary" onClick={() => show('methods')}><SlidersHorizontal /> Edit analysis</button>
        <button className="primary" onClick={exportFile}><Download /> Export</button>
      </div>
    </div>
    <div className="workbench">
      <section className="plot" aria-labelledby="analysis-title">
        <div className="plotHead">
          <div>
            <p className="kicker">{study.agents && <span className="agentBadge">gpt-6.2-sol · </span>}{file.method}</p>
            <h1 id="analysis-title">{study.title}</h1>
          </div>
          <button className="icon" onClick={() => expand(!full)} aria-label={full ? 'Exit full screen' : 'Expand figure'}
            title={full ? 'Exit full screen' : 'Expand figure'}>{full ? <Minimize2 /> : <Fullscreen />}</button>
        </div>
        <div className="chartArea"><Figure study={study} selection={selection} select={select} /></div>
        <div className="plotFoot">
          {marks > 0 ? <>
            <b>{num(marks)} selected</b>
            <button className="subtle" onClick={() => select({})}><X /> Clear</button>
          </> : <span><MousePointer2 /> Select a mark or drag across a group</span>}
          <button className="inspect" onClick={() => show('rows')}>
            <Table2 /> {marks ? 'Inspect ' + rowsText(picked) : 'View source rows'}
          </button>
        </div>
      </section>
      <aside className="findings" aria-label="Analysis details">
        <h2>Result</h2>
        <p className="finding">{study.caption}</p>
        <div className="stats">
          <button onClick={() => show('rows')} title="Inspect source records">
            <b>{num(facts.used)}</b> of {num(facts.scope)} rows used
          </button>
          {facts.excluded > 0 && <button onClick={() => show('excluded')}>{num(facts.excluded)} excluded</button>}
        </div>
        <p className="method">{study.method}</p>
        <AgentNotes study={study} select={select}/>
        <details>
          <summary>Why this figure? <ChevronDown /></summary>
          <p><b>{study.design.selected}</b></p>
          <p>{study.design.rationale}</p>
          {file.matches.length > 0 && <p>Matched terms · {file.matches.join(', ')}</p>}
          {study.design.options.filter(opt => opt.rejection).map((opt,i) =>
            <p key={i}><b>{opt.name}</b> · {opt.rejection}</p>)}
        </details>
        {!!file.warnings.length && <details className="notes" open={file.warnings.some(w => /unsupported|unavailable|summary only/i.test(w))}>
          <summary>Notes and limits ({file.warnings.length}) <ChevronDown /></summary>
          {file.warnings.map((w,i) => <p key={i}>{w}</p>)}
        </details>}
        <details>
          <summary><span><CheckCircle2 /> Figure checks</span> <ChevronDown /></summary>
          <p>All declared result rows have a bound mark. A sample mark responded to hover, click and keyboard events at each size.</p>
          {study.checks.views?.map(v => <p key={v.width}>{v.width} × {v.height} · {v.marks} marks</p>)}
          <p>These checks cover binding and interaction. Review the analysis and readability separately.</p>
        </details>
        <form className="follow" onSubmit={e => {
          e.preventDefault()
          if (live || question.trim()) (live ? requestAI : analyze)({uploadId: file.id, parent: study.id, selection, question: question.trim(),
            config: {method: 'auto', types: file.config.types}, scope: marks ? 'selected' : 'current'})
        }}>
          <label htmlFor="follow">Ask about {marks ? rowsText(picked) : 'this table'}</label>
          <fieldset className="followModes" aria-label="Follow-up method">
            <button type="button" aria-pressed={!live} onClick={()=>useAgents(false)}>On device</button>
            <button type="button" aria-pressed={live} onClick={()=>useAgents(true)}>{previewOnly?'AI preview':'AI agents'}</button>
          </fieldset>
          <div><textarea id="follow" rows={2} autoComplete="off" spellCheck={false} value={question} maxLength={600}
            onChange={e => ask(e.target.value)}
            onKeyDown={e => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault(); e.currentTarget.form?.requestSubmit()
              }
            }}
            placeholder={live ? "Ask a question or let the agents choose…" : "Describe a comparison or trend…"} />
            <button className="primary icon" aria-label={live?"Review AI question":"Run question"} disabled={!live && !question.trim()}><ArrowUp /></button>
          </div>
          <small>{live?'Review what will be sent before each run. You can ask in English or Chinese.':
            'Use column names in English or Chinese. Questions are matched to supported calculations.'}</small>
        </form>
      </aside>
    </div>
    {panel && <FilePanel study={study} query={query} selection={selection} startRows={panel !== 'methods'}
      excluded={panel === 'excluded'} close={() => show('')} locate={s => { select(s); show('') }}
      analyze={job => { show(''); analyze(job) }} />}
  </main>
}
