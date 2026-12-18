import { useState } from 'react'
import { useReviewText } from './reviewLanguage'
import { ChevronDown, SlidersHorizontal } from 'lucide-react'
import { bySize, comparability, format, metrics, sizeOf } from './metrics'
import type { Checks, Metric, Viewport } from './metrics'
import type { Study } from './types'

export function PaneSplit({ value, change, min=32 }: {
  value: number
  change: (percent: number) => void
  min?: number
}) {
  const t = useReviewText()
  return <label className="splitPanes">
    <span>{t('Split')}</span>
    <input type="range" aria-label={t('Left chart width')} min={min} max={100-min}
      value={value} aria-valuetext={value+'%'} onChange={e=>change(Number(e.target.value))} />
    <output>{value}%</output>
  </label>
}

export function Missing() {
  return <span className="unrecorded" title="Not recorded" lang="zh">未记录</span>
}

function ViewChoice({ sizes, value, set }: {
  sizes: string[]
  value: string
  set: (v: string) => void
}) {
  const t = useReviewText()
  if (!sizes.length) return null
  return (
    <select aria-label={t('Measured viewport')} value={value} onChange={(e) => set(e.target.value)}>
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

function translated(t:(v:string)=>string, value?:string) {
  return value == null ? <Missing /> : t(value)
}

function Observed({ view }: { view: Viewport }) {
  const t = useReviewText()
  const network = view.network
  return (
    <>
      <dl className="observed-values">
        {metrics(view).map((m) => (
          <div key={m.label}>
            <dt>{t(m.label)}</dt><dd>{translated(t, reading(m, view))}</dd>
          </div>
        ))}
        {network?.baseline_id && (
          <>
            <div><dt>{t('Equal-width ink vs reference')}</dt>
              <dd>{format(network.ink_ratio, 'ratio') ?? <Missing />}</dd></div>
            <div><dt>{t('Weighted ink vs reference')}</dt>
              <dd>{format(network.weighted_ink_ratio, 'ratio') ?? <Missing />}</dd></div>
          </>
        )}
      </dl>
      {network?.baseline_id && <small>{t('Ink reference')} · {network.baseline_id}</small>}
      {!!view.encodings?.length && (
        <div className="readback">
          <strong>{t('Encoding checks')}</strong>
          {view.encodings.map((m, i) => (
            <div key={i}>
              <span>{m.table}.{m.field} → {m.channel}</span>
              <b>{m.ok == null ? <Missing /> : t(m.ok ? 'Pass' : 'Failed')}</b>
            </div>
          ))}
        </div>
      )}
    </>
  )
}

export function EvidenceMetrics({ checks }: { checks?: Checks }) {
  const t = useReviewText()
  const sizes = checks?.views?.map(sizeOf) || []
  const [key, set] = useState('')
  const selected = sizes.includes(key) ? key : sizes[0]
  const view = checks && bySize(checks, selected)
  if (!view) return <Missing />
  return (
    <div className="activity-metrics">
      <div className="metric-bar">
        <b>{t('Saved viewport')}</b>
        <ViewChoice sizes={sizes} value={selected} set={set} />
      </div>
      <div className="metric-flags">
        {view.issues == null ? <Missing /> : view.issues.length
          ? view.issues.map((s) => <span key={s}>{t(s.replaceAll('_', ' '))}</span>)
          : <small>{t('No flags in this test')}</small>}
      </div>
      <Observed view={view} />
    </div>
  )
}

export function Comparison({ before, after, same, limit = 3 }: {
  limit?: number
  before: Study
  after: Study
  same: boolean
}) {
  const t = useReviewText()
  const sizes = [...new Set([...(before.checks.views || []), ...(after.checks.views || [])].map(sizeOf))]
  const [key, set] = useState(sizes[0])
  const [open, expand] = useState(false)
  const x = bySize(before.checks, key), y = bySize(after.checks, key)
  const reason = comparability(before, after, x, y, same)
  const items = metrics(x, y)
  const highlights = items.filter((m) => reading(m, x) && reading(m, y)).slice(0, limit)
  const ink = !reason && y?.network?.baseline_id === before.id ? y.network : null
  return (
    <section className="comparison" aria-label={t('Compare saved metrics')}>
      <div className="metric-bar">
        <button type="button" aria-expanded={open} aria-controls="metric-breakdown"
          onClick={() => expand(!open)}>
          <SlidersHorizontal aria-hidden /> {t('Metrics')} <ChevronDown aria-hidden />
        </button>
        {!sizes.length ? <Missing /> : reason ? (
          <span className="comparison-note">{t(reason)} · {t('no difference calculated')}</span>
        ) : (
          <div className="metric-highlights">
            {highlights.map((m) => (
              <span key={m.label}>{t(m.label)}
                <b>{t(reading(m, x) ?? '—')} → {t(reading(m, y) ?? '—')}</b>
              </span>
            ))}
          </div>
        )}
        <ViewChoice sizes={sizes} value={key} set={set} />
      </div>
      <div className="metric-breakdown" id="metric-breakdown" hidden={!open}
        role="region" aria-label={t('Measurement differences')} tabIndex={0}>
        <p id="comparison-source">
          {t('Saved preflight measurements. Changes to the displayed figures do not update these values.')}
          {' '}{reason ? t(reason) + ' · ' + t('Differences withheld.') : t('Change = current − previous. pp = percentage points.')}
        </p>
        {ink && (
          <p className="ink-check">
            {t('Ink relative to previous · Equal width')} <b>{format(ink.ink_ratio, 'ratio') ?? <Missing />}</b>
            {' · '}{t('Weighted')} <b>{format(ink.weighted_ink_ratio, 'ratio') ?? <Missing />}</b>
          </p>
        )}
        <table aria-label={t('Saved metrics')} aria-describedby="comparison-source">
          <thead>
            <tr><th>{t('Metric')}</th><th>{t('Previous')}</th><th>{t('Current')}</th><th>{t('Change')}</th></tr>
          </thead>
          <tbody>
            {items.map((m) => (
              <tr key={m.label}>
                <th scope="row">{t(m.label)}</th>
                <td>{translated(t, reading(m, x))}</td>
                <td>{translated(t, reading(m, y))}</td>
                <td>{reason ? '—' : t(delta(m, x, y) ?? '—')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
