import type { Decision, Receipt, Spotlight } from './live'
import type { FileQuery } from '../src/Files'
import type { Brief, Design, FileProfile, FileSource, FileStudy, Study, Tables } from '../src/types'

declare const __WORKER__: string
export type Workspace = {
  files: {maxBytes: number; active: (FileSource & {versions: number; digest: string})[]}
  runs: (Brief & {question: string})[]
}
export const empty = (): Workspace => ({files: {active: [], maxBytes: 8388608}, runs: []})
export type Opened = Workspace & { result: FileProfile | { name: string; chooseSheet: true; sheets: string[] } }
export type Result = Omit<Study, 'code'> & {
  agents?: Decision
  receipts?: Receipt[]
  spotlight?: Spotlight | null
  file: FileStudy
  design: Design
  checks: Study['checks'] & { marks: number }
}
export type Published = Workspace & {study: Result}
export type Draft = {
  id: string; tables: Tables; network?: Study['network']; grammar: object; sizes: [number, number][]
}
export type Status = {phase: 'loading' | 'ready' | 'failed'; message: string}
type Waiting = { resolve: (value: any) => void; reject: (err: Error) => void; timer: number }
const startFailure = 'The analysis engine could not load. Check your connection and retry.'
const startMessage = 'Preparing the analysis engine'

export class Engine {
  private worker?: Worker
  private serial = 0
  private pending = new Map<number, Waiting>()
  private timer = 0
  private ready = false
  private readonly change: (s: Status) => void

  constructor(change: (s: Status) => void) {
    this.change = change
    this.start()
  }
  start() {
    this.dispose()
    this.change({phase: 'loading', message: startMessage})
    try {
      const worker = new Worker('./browser/worker.js?v=' + __WORKER__, { name: 'ScholarLens' })
      this.worker = worker
      this.timer = window.setTimeout(() => this.fail(startFailure), 150000)
      worker.onerror = e => {
        e.preventDefault()
        this.fail(this.ready ? 'The worker stopped. Open your file again.' : startFailure)
      }
      worker.onmessage = ({data}) => {
        if (this.worker !== worker) return
        if (data.progress) return this.change({phase: 'loading', message: data.progress})
        if (data.failed) return this.fail(startFailure)
        if (data.ready) {
          this.ready = true
          clearTimeout(this.timer)
          this.change({phase: 'ready', message: 'Ready'})
          return
        }
        const pending = this.pending.get(data.id)
        if (!pending) return
        this.pending.delete(data.id)
        clearTimeout(pending.timer)
        if (data.error) pending.reject(new Error(data.error))
        else pending.resolve(data.value)
      }
    } catch { this.fail(startFailure) }
  }
  dispose() {
    clearTimeout(this.timer)
    this.worker?.terminate()
    this.worker = undefined
    this.ready = false
    for (const item of this.pending.values()) {
      clearTimeout(item.timer)
      item.reject(new Error('Analysis interrupted. Please reopen the file.'))
    }
    this.pending.clear()
  }
  private fail(message: string) {
    this.dispose()
    this.change({phase: 'failed', message})
  }
  send<T>(op: string, payload: object = {}, buffer?: ArrayBuffer): Promise<T> {
    const worker = this.worker
    if (!this.ready || !worker) return Promise.reject(new Error('Wait for the analysis engine to finish loading.'))
    return new Promise((resolve, reject) => {
      const id = ++this.serial
      const timer = window.setTimeout(() => {
        this.fail('The worker reached its time limit and was cleared. Retry with a smaller file.')
      }, op === 'open' ? 30000 : 45000)
      this.pending.set(id, {resolve, reject, timer})
      worker.postMessage({id, op, payload, buffer}, buffer ? [buffer] : [])
    })
  }
  query: FileQuery = (path, data) => this.send(path === '/rows' ? 'rows' : 'profile', data)
}
