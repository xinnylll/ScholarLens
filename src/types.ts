import type { Checks } from './metrics'

export type Row = Record<string, string | number | null>
export type Tables = Record<string, Row[]>
export type Selection = Record<string, number[]>
export type Design = {
  selected: string
  grammar?: object
  rationale: string
  options: { name: string; basis: string; rejection?: string }[]
  primitives: string[]
  marks: { table: string; tag: string; channels?: Record<string, string> }[]
  hierarchy?: { table: string; field: string }
}
type Issue = { kind:string; at:string; detail:string }
export type RenderContract = {
  version:number
  targets:{table:string; fields:string[]; channels:Record<string,string>; count:number}[]
}
export type Gate = {
  status:'pass'|'soft_optimize'|'must_fix'
  failures:Issue[]
  suggestions:Issue[]
  tables:{table:string; rows:number; fields:Record<string,{missing:number;nulls:number;null_rate:number}>}[]
}
export type Step = {
  budget?: { requests:number; tokens:number }
  gate?: Gate
  contract?: RenderContract
  preview?: Record<string,{columns:string[]; count:number; sample:Row[]}>
  artifacts?: Record<string,{id:string; storage:string}>
  sql?: Record<string,string>
  source_preview?: string
  code_hash?: string
  role: string
  action: string
  detail: string
  seconds: number
  design?: Design
  measurement?: {
    seed?: number
    groups?: number
    count?: number
    modularity?: number
    elapsed_ms?: number
    warning?: string
    rows: number
  }
  stage?: string
  checks?: Checks
}
export type Lineage = {
  op: string
  table: string
  fields: string[]
  source: string
  edges?: string
  context?: string
  rows: { indexes: number[]; incident?: number[]; id?: number | string }[]
}
export type Brief = {
  id: string
  title: string
  example: boolean
  edition?: string | null
  mock?: boolean
  archived?: boolean
  created: number
  parent?: string
  fingerprint: string
  fileId?: string
  fileName?: string
}
export type Study = Brief & {
  elapsed_ms?:Record<string,number>
  gate?:Gate
  contract?:RenderContract
  file?: FileStudy
  libraries?: Record<string, string>
  scripted_calls?: number
  network?: Record<string, unknown> | null
  snapshot?: string
  operators?: Record<string, string>[]
  design?: Design
  lineage?: Lineage[]
  trace?: Record<string, unknown>[]
  displayRevision?: { id: string }
  question: string
  scope: string
  goal: string
  method: string
  algorithm: string
  code: string
  caption: string
  checks: Checks & { byTable?: Record<string, number> }
  tables: Tables
  history: Step[]
  queries: Record<string, string>
  enrichments?: Record<string,string>
  model: string
  tokens: number
  calls: number
  selection: Selection
  linkedFrom?: string
}
export type Info = {
  token: string
  files?: { maxBytes: number; active: (FileSource & { versions: number })[] }
  runs: Brief[]
  dataset: {
    years: number[][]
    counts: Record<string, number>
    retrieved: string
    sha256: string
    params: Record<string, string>
    records: number
  }
  config: { provider: string; model: string; live: boolean }
}
export function saveFile(name: string, body: string) {
  const url = URL.createObjectURL(new Blob([body], { type: 'text/plain;charset=utf-8' }))
  const el = document.createElement('a')
  el.href = url
  el.download = name
  el.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
export const entries = (s: Selection, t: Tables) =>
  Object.entries(s).flatMap(([k, a]) => a.map((i) => t[k]?.[i]).filter(Boolean))
const rowNames = (row: Row) => Object.entries(row)
  .filter(([key, value]) => /(^|_)name$/i.test(key) && typeof value === 'string' && value.trim())
  .map(([, value]) => String(value).trim())
const rowIds = (row: Row) => Object.values(row)
  .filter((value): value is string => typeof value === 'string' && /^[A-Z][0-9]{6,}$/.test(value))

export function selectionLabel(row: Row, tables: Tables) {
  const names = new Set(rowNames(row))
  const ids = new Set(rowIds(row))
  if (!names.size && ids.size) {
    // A row with multiple entities cannot safely label any one of their IDs.
    const lookup = new Map<string, string | null>()
    for (const rows of Object.values(tables))
      for (const other of rows) {
        const keys = rowIds(other)
        if (keys.length !== 1 || !ids.has(keys[0])) continue
        const values = rowNames(other)
        if (values.length !== 1) continue
        const prev = lookup.get(keys[0])
        lookup.set(keys[0], prev === undefined || prev === values[0] ? values[0] : null)
      }
    for (const id of ids) {
      const name = lookup.get(id)
      if (name) names.add(name)
    }
  }
  const text = Object.values(row).filter(x => typeof x === 'string' && !/^[A-Z]\d+|^https?:|^\[|^\{/.test(x))
  return ([...names].join(' · ') || text.slice(0, 2).join(' · ') || String(Object.values(row)[0] ?? '')).slice(0, 65)
}

export const label = (v: string) => v.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase())
export const count = (s: Selection) => Object.values(s).reduce((a, b) => a + b.length, 0)
export async function get<T>(url: string): Promise<T> {
  const r = await fetch(url)
  if (!r.ok) throw Error('Unable to open the saved result')
  return r.json()
}

export type FileSource = { id: string; name: string; sheet?: string; count: number; size: number }
export type FileConfig = {
  method: string
  stat?: string | null
  x?: number | null
  y?: number | null
  z?: number | null
  period?: string
  focus?: string
  types?: Record<string, string>
}
export type FileField = {
  index: number
  name: string
  kind: string
  valid: number
  distinct: number
  unit: string
  invalid: number
  missing: number
  note: string
  inferred: string
  min?: number | string
  max?: number | string
}
export type FileChoice = {
  method: string
  label: string
  focus?: string[]
  defaults: FileConfig
  roles: [string, string][]
  stats: string[]
  reason: string
  score: number
  automatic: boolean
}
export type FileProfile = FileSource & {
  digest: string
  fields: FileField[]
  choices: FileChoice[]
  config: FileConfig
  warnings: string[]
  format: string
  locator: string
  encoding?: string
  reason: string
  matches: string[]
}
export type FileStudy = FileProfile & {
  facts: { scope: number; used: number; excluded: number }
  members: Record<string, number[][]>
  method: string
  scope: string
  positions: number[]
  indices: number[]
}
export type FileJob = {
  uploadId: string
  config?: FileConfig
  question?: string
  scope: 'all' | 'current' | 'selected'
  parent?: string
  selection?: Selection
}
