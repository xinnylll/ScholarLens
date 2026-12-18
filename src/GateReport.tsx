import { useContext } from 'react'
import { ReviewLanguage, useReviewText } from './reviewLanguage'
import { sizeOf } from './metrics'
import type { Checks } from './metrics'
import type { Gate, RenderContract } from './types'

const terms: Record<string,string> = {
  horizontal_scroll: 'Horizontal scrolling', edge_crossings:'Crossing edges',
  small_component:'Small main component', category_overload:'Many colour categories',
  node_edge_occlusion:'Edges under nodes', label_edge_occlusion:'Edges under labels',
  missing_direct_names:'Few direct labels', edge_hit_miss:'Dense edge hit test',
  interaction:'Check tooltip and selection', ambiguity:'Ambiguous paths',
  label_overlap:'Overlapping labels', node_overlap:'Overlapping nodes',
  truncated_axis:'Check axis origin', discrete_smoothing:'Check smoothing',
}

export function issueLabel(text:string) {
  return Object.hasOwn(terms,text) ? terms[text] : text.replaceAll('_',' ')
}

export function GateReport({gate, contract, checks}:{
  gate?: Gate
  contract?: RenderContract
  checks?: Checks
}) {
  const zh=useContext(ReviewLanguage)==='zh'
  const t=useReviewText()
  if (!gate) return null
  const notes=[...gate.failures, ...gate.suggestions]
  const status=gate.status==='pass' ? 'Checks passed'
    : gate.status==='soft_optimize' ? 'Available with suggestions' : 'Repair required'
  return <div className="gateReport">
    <strong>{t(status)}</strong>
    {gate.tables.map(row=>{
      const target=contract?.targets.find(v=>v.table===row.table)
      return <details className="checkedTable" key={row.table}>
        <summary>{row.table} · {row.rows.toLocaleString('en-US')} {t('rows')}
          {target && <> · {t('Expected marks')} <b>{target.count}</b></>}
        </summary>
        {target && checks?.views?.map(view=>{
          const binding=view.bindings?.find(v=>v.table===row.table)
          return <p className="observedCount" key={sizeOf(view)}>
            {sizeOf(view)} · {t('Visible marks')} <b>{binding?.visible ?? t('Not recorded')}</b>
            {binding && <> · {t('Rows bound')} {binding.covered}/{binding.total}</>}
          </p>
        })}
        <dl>{Object.entries(row.fields).map(([name,f])=>{
          const channels=Object.entries(target?.channels || {}).filter(([,field])=>field===name).map(([ch])=>ch)
          return <div key={name}>
            <dt>{name}{channels.length>0 && <b> → {channels.join(', ')}</b>}</dt>
            <dd>{t('Nulls')} {f.nulls} ({(100*f.null_rate).toFixed(1)}%) · {t('Missing')} {f.missing}</dd>
          </div>
        })}</dl>
      </details>
    })}
    {notes.length>0 && <details open={gate.status==='must_fix'}>
      <summary>{t('Verification notes')} · {notes.length}</summary>
      {notes.map((s,i)=><p key={i}>
        {zh && s.kind==='nulls' ? t('Nulls')+' · '+s.detail.replace(/ null$/,'')
          : zh ? t(s.detail.replaceAll('_',' ')) : issueLabel(s.detail)} <small>{s.at}</small>
      </p>)}
    </details>}
  </div>
}
