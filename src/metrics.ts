import type { Study } from './types'

export type Viewport = {
  width: number
  height: number
  marks?: number
  visible?: number
  bindings?: { table: string; visible?: number; covered: number; total: number; coverage: number | null }[]
  encodings?: { table: string; field: string; channel: string; ok?: boolean }[]
  select?: boolean
  keyboard_select?: boolean
  tooltip?: boolean
  issues?: string[]
  layout?: Partial<{
    horizontal_scroll_px: number
    label_overlap: number
    clipped: number
    overflow: number
    discrete_smoothing: boolean | null
    truncated_axis: boolean | null
  }>
  network?: {
    limits?: Record<string, number>
    baseline_id?: string | null
    edge_crossings?: number | null
    component?: { share: number; direct_names: number | null; threshold: number | null } | null
    node_edge_occlusion?: number | null
    node_overlap?: number | null
    label_edge_occlusion?: number | null
    ink_pixels?: number | null
    weighted_pixels?: number | null
    ink_ratio?: number | null
    weighted_ink_ratio?: number | null
    ambiguity?: number | null
    detour?: number | null
    stress?: number | null
  } | null
}

export type Checks = {
  metric_version?: number
  views?: Viewport[]
  design?: {
    coverage: { table: string; rows: number; tag: string }[]
    calls: string[]
    groups?: number
    leaves?: number
  }
}

export const sizeOf = (v: Viewport) => v.width + ' × ' + v.height
export const bySize = (study: Checks, size: string) =>
  study.views?.find((v) => sizeOf(v) === size)

type Unit = 'count' | 'percent' | 'ratio' | 'index' | 'flag'
type Value = number | boolean | undefined | null
export type Metric = { label: string; unit: Unit; read: (v: Viewport) => Value }

const common: Metric[] = [
  { label: 'Visible marks', unit: 'count', read: (v) => v.visible },
  { label: 'Label overlap pairs', unit: 'count', read: (v) => v.layout?.label_overlap },
  { label: 'Horizontal scroll (px)', unit: 'count', read: (v) => v.layout?.horizontal_scroll_px },
  { label: 'Clipped labels', unit: 'count', read: (v) => v.layout?.clipped },
  { label: 'Smoothed discrete values', unit: 'flag', read: (v) => v.layout?.discrete_smoothing },
  { label: 'Unmarked truncated axis', unit: 'flag', read: (v) => v.layout?.truncated_axis },
  { label: 'Pointer selection', unit: 'flag', read: (v) => v.select },
  { label: 'Keyboard selection', unit: 'flag', read: (v) => v.keyboard_select },
  { label: 'Tooltip', unit: 'flag', read: (v) => v.tooltip },
]
const graph: Metric[] = [
  { label: 'Edge crossings', unit: 'count', read: (v) => v.network?.edge_crossings },
  { label: 'Node–edge occlusions', unit: 'count', read: (v) => v.network?.node_edge_occlusion },
  { label: 'Ambiguous length', unit: 'percent', read: (v) => v.network?.ambiguity },
  { label: 'Largest component area', unit: 'percent', read: (v) => v.network?.component?.share },
  { label: 'Direct names', unit: 'count', read: (v) => v.network?.component?.direct_names },
  { label: 'Overlapping node pairs', unit: 'count', read: (v) => v.network?.node_overlap },
  { label: 'Label–edge occlusions', unit: 'count', read: (v) => v.network?.label_edge_occlusion },
  { label: 'Equal-width ink (px)', unit: 'count', read: (v) => v.network?.ink_pixels },
  { label: 'Weighted ink (px)', unit: 'count', read: (v) => v.network?.weighted_pixels },
  { label: 'Detour', unit: 'ratio', read: (v) => v.network?.detour },
  { label: 'Stress', unit: 'index', read: (v) => v.network?.stress },
]

export function metrics(a?: Viewport, b?: Viewport): Metric[] {
  const views = [a, b].filter((v): v is Viewport => !!v)
  const tables = new Set(views.flatMap((v) => v.bindings?.map((m) => m.table) || []))
  const coverage = [...tables].map((table): Metric => ({
    label: 'Coverage · ' + table, unit: 'percent',
    read: (v) => v.bindings?.find((m) => m.table === table)?.coverage,
  }))
  const active = (m: Metric) => views.some((v) => m.read(v) != null)
  return [
    ...(a?.network || b?.network ? graph : []),
    ...coverage,
    ...common.filter((m) => m.unit !== 'flag' || active(m)),
  ]
}

export function format(x: Value, unit: Unit, delta = false): string | undefined {
  if (typeof x === 'boolean') return x ? 'Yes' : 'No'
  if (typeof x !== 'number' || !Number.isFinite(x)) return
  const amount = unit === 'percent' ? x * 100 : x
  const suffix = unit === 'percent' ? (delta ? ' pp' : '%') : unit === 'ratio' ? '×' : ''
  const digits = unit === 'count' ? 0 : unit === 'percent' ? 2 : 3
  const absolute = Math.abs(amount)
  const sign = amount < 0 ? '−' : amount > 0 && delta ? '+' : ''
  if (amount && absolute < 10 ** -digits) return sign + absolute.toExponential(1) + suffix
  return sign + absolute.toLocaleString('en-US', { maximumFractionDigits: digits }) + suffix
}

// Link rows only when the source, key order and every cell agree. Fingerprints are a fast precheck.
export function sameRows(a?: Study, b?: Study) {
  return !!(a && b && a.fingerprint && a.fingerprint === b.fingerprint &&
    a.snapshot && a.snapshot === b.snapshot && JSON.stringify(a.tables) === JSON.stringify(b.tables))
}

export function comparability(a: Study, b: Study, x?: Viewport, y?: Viewport, same = false) {
  if (!x || !y || !a.checks.metric_version || !b.checks.metric_version)
    return 'Missing viewport measurements'
  if (!same) return 'Different data'
  if (sizeOf(x) !== sizeOf(y) || a.checks.metric_version !== b.checks.metric_version)
    return 'Different measurement settings'
  if (x.network || y.network) {
    if (!a.network || !b.network || JSON.stringify(a.network) !== JSON.stringify(b.network) ||
      !x.network?.limits || !y.network?.limits ||
      JSON.stringify(x.network.limits) !== JSON.stringify(y.network.limits))
      return 'Different graph roles or measurement settings'
    if (y.network.baseline_id && y.network.baseline_id !== a.id) return 'Different reference version'
  }
  return ''
}
