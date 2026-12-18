import { useEffect, useRef } from 'react'
import type { ReactNode } from 'react'
import { ArrowRight, Code2, FileJson, FileSpreadsheet, Trash2, X } from 'lucide-react'
import type { Workspace } from './client'
import { previewOnly } from './live'

export function Modal({title, close, children}: {title: string; close: () => void; children: ReactNode}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const el = ref.current!
    el.showModal()
    return () => el.close()
  }, [])
  return <dialog className="modal" ref={ref} aria-label={title}
    onClick={e => { if (e.target === ref.current) close() }} onCancel={e => { e.preventDefault(); close() }}>
    <section>
      <div className="dialogHead"><h2>{title}</h2><button className="icon" aria-label="Close" onClick={close}><X /></button></div>
      {children}
    </section>
  </dialog>
}

export function Guide() {
  return <div className="guide">
    <h3>Start with one table</h3>
    <p>Choose a CSV or TSV with column names, a visible Excel worksheet (.xlsx or .xls) or a JSON array of records. If a workbook or JSON object offers multiple tables, choose one. Save formula results in Excel first.</p>
    <p>Each file can contain up to 8 MiB, 50,000 data rows, 80 columns and 250,000 cells. All limits apply together. A large or complex file may exceed the memory or processing time available on this device.</p>
    <h3>Let the data guide the first view</h3>
    <p>Leave the question blank to infer column types and find a suitable calculation. Supported methods include counts, grouped comparisons, time series, distributions, paired measurements, proportions, cross-tabulation and network analysis.</p>
    <p>For a specific question, include exact column names and a calculation in English or Chinese. Try “median body_mass_g by species” on the penguin sample. On-device questions use local rules and can be ambiguous. Check the result and use Edit analysis to adjust fields, types and methods.</p>
    <h3>Work with the agents</h3>
    {previewOnly && <p className="hostNotice">The model service is currently private. You can inspect recorded file analyses and preview a field summary. Use On device for new analyses.</p>}
    <p>When access is enabled, choose AI agents before opening a file or on a follow-up. Enter your host's code. The Planner chooses a method and the Analyst assigns columns. After the local calculation, Visualization chooses a mark mapping and selection action. The Reviewer checks the choices against browser measurements. You can inspect agent activity and source records in the result.</p>
    <h3>Check the evidence</h3>
    <p>Hover for details. Click a mark, press Enter or drag across a group. Shift-click to add marks. View source rows to trace a value, or run a follow-up on selected records. History keeps up to 8 files and 32 results per file in this tab.</p>
    <h3>Privacy and exports</h3>
    <p>On device keeps both your data and question in this tab. AI agents requires an access code. Before each run, review the question, field names and counts sent through the protected service to 168hours for gpt-6.2-sol. Later steps share analysis decisions, result counts and browser checks. Avoid sensitive questions and column names. Refreshing the page clears this tab. Downloaded figures and records can contain sensitive values and remain on your device.</p>
    <h3>Public examples</h3>
    <p><a href="https://github.com/allisonhorst/palmerpenguins" target="_blank" rel="noreferrer">Palmer Station LTER</a> · Palmer penguins, Horst, Hill and Gorman (CC0). <a href="https://github.com/datasets/co2-ppm" target="_blank" rel="noreferrer">NOAA Global Monitoring Laboratory</a> · Annual atmospheric CO₂ at Mauna Loa, in ppm. <a href="https://github.com/networkx/networkx/blob/networkx-3.5/networkx/generators/social.py" target="_blank" rel="noreferrer">Zachary’s karate club</a> · NetworkX edge data.</p>
    <p><a href="./browser/NOTICE.txt" target="_blank" rel="noreferrer">Runtime licenses</a> · <a href="./third-party.md" target="_blank" rel="noreferrer">Third-party notices</a></p>
  </div>
}

export function History({workspace, open, retry, discard, clear}: {
  workspace: Workspace; open: (id: string) => void; retry: (id: string) => void;
  discard: (id: string) => void; clear: () => void
}) {
  return <>
    <p className="hint">Saved in memory for this tab. Refreshing the page clears all files and results.</p>
    {workspace.files.active.map(file => <div className="historyFile" key={file.id}>
      <div className="fileName"><FileSpreadsheet /><span><b>{file.name}</b>
        <small>{file.sheet && file.sheet + ' · '}{file.count.toLocaleString()} rows · SHA-256 {file.digest.slice(0,10)}</small></span>
        <button className="icon danger" title="Remove file" aria-label={'Remove ' + file.name}
          onClick={() => discard(file.id)}><Trash2 /></button></div>
      {workspace.runs.filter(s => s.fileId === file.id).map(s =>
        <button className="historyRun" key={s.id} onClick={() => open(s.id)}><span>{s.title}<small>{s.question}</small></span><ArrowRight /></button>)}
      <button className="subtle" onClick={() => retry(file.id)}>Analyze entire table</button>
    </div>)}
    <button className="secondary danger" onClick={clear}><Trash2 /> Clear workspace</button>
  </>
}

export function Exports({save}: {save: (kind: 'json' | 'html') => void}) {
  return <>
    <p className="hint">Both downloads include calculated values. Check for sensitive information before sharing them.</p>
    <button className="choice" onClick={() => save('html')}><Code2 />
      <span><b>Interactive HTML</b><small>A standalone figure that opens offline.</small></span><ArrowRight /></button>
    <button className="choice" onClick={() => save('json')}><FileJson />
      <span><b>Analysis record</b><small>Results, field settings, source row numbers, file hash and checks.</small></span><ArrowRight /></button>
  </>
}
