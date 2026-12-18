import { ArrowRight, CircleCheck, LoaderCircle, SlidersHorizontal } from 'lucide-react'
import type { Gate, Step } from './types'
import './live.css'

const terms: Record<string,string> = {
  horizontal_scroll: 'Horizontal scrolling', edge_crossings:'Crossing edges',
  small_component:'Small main component', category_overload:'Many colour categories',
  node_edge_occlusion:'Edges under nodes', label_edge_occlusion:'Edges under labels',
  missing_direct_names:'Few direct labels', edge_hit_miss:'Dense edge hit test',
  interaction:'Check tooltip and selection', ambiguity:'Ambiguous paths',
  label_overlap:'Overlapping labels', node_overlap:'Overlapping nodes',
  truncated_axis:'Check axis origin', discrete_smoothing:'Check smoothing',
}

export function TableSample({step}:{step:Step}) {
  if (!step.preview) return null
  return <div className="sampleSet">
    {Object.entries(step.preview).map(([table,meta])=>
      <details key={table} open={Object.keys(step.preview!).length===1}>
        <summary>{table} · {meta.count.toLocaleString('en-US')} rows · {meta.columns.length} fields</summary>
        <div tabIndex={0}>
          <table aria-label={table+' sample'}>
            <thead><tr>{meta.columns.map(k=><th key={k}>{k}</th>)}</tr></thead>
            <tbody>{meta.sample.map((r,i)=><tr key={i}>
              {meta.columns.map(k=><td key={k} title={String(r[k]??'')}>{String(r[k]??'—')}</td>)}
            </tr>)}</tbody>
          </table>
        </div>
        {step.artifacts?.[table] && <code>{step.artifacts[table].id.slice(0,23)}… · {step.artifacts[table].storage}</code>}
      </details>)}
  </div>
}

export function LiveRun({steps,question,inspect,cancel}:{steps:Step[],question:string,inspect:()=>void,cancel:()=>void}) {
  const recent = [...steps].reverse()
  const latest = recent[0]
  const sample = recent.find(x=>x.preview)
  const design = recent.find(x=>x.design)?.design
  return <section className="liveRun" aria-label="Live analysis">
    <div className="runSheet">
      <p className="liveKicker"><LoaderCircle className="spin" />{latest?.role ?? 'Starting'}</p>
      <h2>{question}</h2>
      <div role="status" className="runDetail">
        <strong>{latest?.action ?? 'Opening the collection'}</strong>
        <span>{latest?.detail}</span>
      </div>
      {design && <div className="liveChoice"><CircleCheck />{design.rationale}</div>}
      {sample && <><h3>Query sample</h3><TableSample step={sample}/></>}
      <div className="runActions">
        <button className="inspectRun" onClick={inspect}>Inspect this run <ArrowRight /></button>
        <button className="secondary" onClick={cancel}>Cancel</button>
      </div>
    </div>
  </section>
}

export function GateReport({gate}:{gate?:Gate}) {
  if (!gate) return null
  return <div className="gateReport">
    <strong>{gate.status==='pass'?'Checks passed':gate.status==='soft_optimize'?'Available with suggestions':'Repair required'}</strong>
    {gate.tables.map(t=><details key={t.table}>
      <summary>{t.table} · {t.rows.toLocaleString('en-US')} rows</summary>
      {Object.entries(t.fields).map(([k,f])=><p key={k}>{k} · {f.nulls} null ({(100*f.null_rate).toFixed(1)}%) · {f.missing} missing</p>)}
    </details>)}
    {[...gate.failures, ...gate.suggestions].map((s,i)=><p key={i}>{terms[s.detail] || s.detail.replaceAll('_',' ')} <small>{s.at}</small></p>)}
  </div>
}

export function Suggestions({gate,edit}:{gate:Gate,edit:(details:string)=>void}) {
  const notes = [...new Set(gate.suggestions.map(s=>terms[s.detail] || s.detail.replaceAll('_',' ')))]
  if (!notes.length||gate.status!=='soft_optimize') return null
  return <details className="refine">
    <summary>{notes.length} optional {notes.length===1?'improvement':'improvements'}</summary>
    <ul>{notes.map(n=><li key={n}>{n}</li>)}</ul>
    <button onClick={()=>edit(notes.join(', ').slice(0,700))}><SlidersHorizontal /> Draft a follow-up</button>
  </details>
}
