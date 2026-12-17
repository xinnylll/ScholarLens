export type Row = Record<string, string | number | null>
export type Tables = Record<string, Row[]>
export type Selection = Record<string, number[]>
export type Step = { role: string; action: string; detail: string; seconds: number }
export type Brief = {
  id: string
  title: string
  example: boolean
  archived?: boolean
  created: number
  parent?: string
  fingerprint: string
}
export type Study = Brief & {
  displayRevision?: { id: string }
  question: string
  scope: string
  goal: string
  method: string
  algorithm: string
  code: string
  caption: string
  checks: Record<string, any>
  tables: Tables
  history: Step[]
  queries: Record<string, string>
  model: string
  tokens: number
  calls: number
  selection: Selection
  linkedFrom?: string
}
export type Info = {
  token: string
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
export const label = (v: string) => v.replaceAll('_', ' ').replace(/^./, (c) => c.toUpperCase())
export const count = (s: Selection) => Object.values(s).reduce((a, b) => a + b.length, 0)
export async function get<T>(url: string): Promise<T> {
  const r = await fetch(url)
  if (!r.ok) throw Error('Unable to open the saved result')
  return r.json()
}
