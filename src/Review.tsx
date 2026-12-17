import { useState } from 'react'
import { ChevronDown, SlidersHorizontal } from 'lucide-react'
import { bySize, comparability, format, metrics, sizeOf } from './metrics'
import type { Checks, Metric, Viewport } from './metrics'
import type { Study } from './types'

export function Missing() {
  return <span className="unrecorded" title="Not recorded" lang="zh">未记录</span>
}

function ViewChoice({ sizes, value, set }: {
  sizes: string[]
  value: string
  set: (v: string) => void
}) {
  if (!sizes.length) return null
  return (
    <select aria-label="Measured viewport" value={value} onChange={(e) => set(e.target.value)}>
      {sizes.map((key) => <option key={key}>{key}</option>)}
    </select>
  )
}

function reading(m: Metric, v?: Viewport) {
  return v ? format(m.read(v), m.unit) : undefined
}

function delta(m: Metric, x?: Viewport, y?: Viewport) {
  if (!x || !y) return
  const a = m.read(x), b = m.read(y)
  if (typeof a === 'number' && typeof b === 'number') return format(b - a, m.unit, true)
  if (typeof a === 'boolean' && typeof b === 'boolean') return a === b ? 'Same' : 'Changed'
}

function Observed({ view }: { view: Viewport }) {
  const network = view.network
  return (
    <>
      <dl className="observed-values">
        {metrics(view).map((m) => (
          <div key={m.label}>
            <dt>{m.label}</dt><dd>{reading(m, view) ?? <Missing />}</dd>
          </div>
        ))}
        {network?.baseline_id && (
          <>
            <div><dt>Equal-width ink vs reference</dt>
              <dd>{format(network.ink_ratio, 'ratio') ?? <Missing />}</dd></div>
            <div><dt>Weighted ink vs reference</dt>
              <dd>{format(network.weighted_ink_ratio, 'ratio') ?? <Missing />}</dd></div>
          </>
        )}
      </dl>
      {network?.baseline_id && <small>Ink reference · {network.baseline_id}</small>}
      {!!view.encodings?.length && (
        <div className="readback">
          <strong>Encoding checks</strong>
          {view.encodings.map((m, i) => (
            <div key={i}>
              <span>{m.table}.{m.field} → {m.channel}</span>
              <b>{m.ok == null ? <Missing /> : m.ok ? 'Pass' : 'Failed'}</b>
            </div>
          ))}
        </div>
      )}
    </>
  )
}

export function EvidenceMetrics({ checks }: { checks?: Checks }) {
  const sizes = checks?.views?.map(sizeOf) || []
  const [key, set] = useState('')
  const selected = sizes.includes(key) ? key : sizes[0]
  const view = checks && bySize(checks, selected)
  if (!view) return <Missing />
  return (
    <div className="activity-metrics">
      <div className="metric-bar">
        <b>Saved viewport</b>
        <ViewChoice sizes={sizes} value={selected} set={set} />
      </div>
      <div className="metric-flags">
        {view.issues == null ? <Missing /> : view.issues.length
          ? view.issues.map((s) => <span key={s}>{s.replaceAll('_', ' ')}</span>)
          : <small>No flags in this test</small>}
      </div>
      <Observed view={view} />
    </div>
  )
}

export function Comparison({ before, after, same }: {
  before: Study
  after: Study
  same: boolean
}) {
  const sizes = [...new Set([...(before.checks.views || []), ...(after.checks.views || [])].map(sizeOf))]
  const [key, set] = useState(sizes[0])
  const [open, expand] = useState(false)
  const x = bySize(before.checks, key), y = bySize(after.checks, key)
  const reason = comparability(before, after, x, y, same)
  const items = metrics(x, y)
  const highlights = items.filter((m) => reading(m, x) && reading(m, y)).slice(0, 3)
  const ink = !reason && y?.network?.baseline_id === before.id ? y.network : null
  return (
    <section className="comparison" aria-label="Compare saved metrics">
      <div className="metric-bar">
        <button type="button" aria-expanded={open} aria-controls="metric-breakdown"
          onClick={() => expand(!open)}>
          <SlidersHorizontal aria-hidden /> Metrics <ChevronDown aria-hidden />
        </button>
        {!sizes.length ? <Missing /> : reason ? (
          <span className="comparison-note">{reason} · no difference calculated</span>
        ) : (
          <div className="metric-highlights">
            {highlights.map((m) => (
              <span key={m.label}>{m.label}
                <b>{reading(m, x)} → {reading(m, y)}</b>
              </span>
            ))}
          </div>
        )}
        <ViewChoice sizes={sizes} value={key} set={set} />
      </div>
      <div className="metric-breakdown" id="metric-breakdown" hidden={!open}
        role="region" aria-label="Measurement differences" tabIndex={0}>
        <p id="comparison-source">
          Saved preflight measurements. Changes to the displayed figures do not update these values.
          {reason ? ' ' + reason + '. Differences withheld.' : ' Change = current − previous. pp = percentage points.'}
        </p>
        {ink && (
          <p className="ink-check">
            Ink relative to previous · Equal width <b>{format(ink.ink_ratio, 'ratio') ?? <Missing />}</b>
            {' · '}Weighted <b>{format(ink.weighted_ink_ratio, 'ratio') ?? <Missing />}</b>
          </p>
        )}
        <table aria-label="Saved metrics" aria-describedby="comparison-source">
          <thead>
            <tr><th>Metric</th><th>Previous</th><th>Current</th><th>Change</th></tr>
          </thead>
          <tbody>
            {items.map((m) => (
              <tr key={m.label}>
                <th scope="row">{m.label}</th>
                <td>{reading(m, x) ?? <Missing />}</td>
                <td>{reading(m, y) ?? <Missing />}</td>
                <td>{reason ? '—' : delta(m, x, y) ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
