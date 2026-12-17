import React, { useEffect, useRef, useState } from 'react'
import {
  ArrowLeft, ArrowRight, ChevronRight, Database, FileSpreadsheet, FileUp, Layers,
  LoaderCircle, LockKeyhole, SlidersHorizontal, Table2, Trash2, X,
} from 'lucide-react'
import { count, label } from './types'
import type { FileField, FileJob, FileProfile, FileStudy, Info, Selection, Study } from './types'

type Basic = { info: Info; close: () => void; analyze: (job: FileJob) => void }
type Sheets = { chooseSheet: true; name: string; sheets: string[] }
type Scope = 'selected' | 'current' | 'all' | 'used' | 'excluded'
type Page = {
  locator: string
  total: number
  rows: { index: number; position: number; values: (number | string | boolean | null)[] }[]
  columns: string[]
}

export type FileQuery = <T>(path: '/profile' | '/rows', data: object) => Promise<T>

export async function request<T>(info: Info, path: string, data: object, headers?: Record<string, string>): Promise<T> {
  const raw = data instanceof File
  const response = await fetch('/api/files' + path, {
    method: 'POST', cache: 'no-store',
    headers: {
      'Content-Type': raw ? 'application/octet-stream' : 'application/json',
      'X-ScholarLens': info.token, ...headers,
    },
    body: raw ? data : JSON.stringify(data),
  })
  const result = await response.json()
  if (!response.ok) throw new Error(result.error || 'Unable to read the file. Refresh to retry.')
  return result
}

function Dialog({ title, close, children, wide = false, locked = false }: {
  title: string; close: () => void; children: React.ReactNode; wide?: boolean; locked?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const dialog = ref.current!
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog aria-label={title} className={'fileDialog' + (wide ? ' fileWide' : '')} ref={ref}
      onCancel={e => { e.preventDefault(); if (!locked) close() }}
      onClick={e => { if (e.target === ref.current && !locked) close() }}>
      <div className="fileShell">
        <div className="fileHeading">
          <h2>{title}</h2>
          <button className="icon" aria-label="Close file panel" onClick={close} disabled={locked}><X /></button>
        </div>
        {children}
      </div>
    </dialog>
  )
}

const size = (bytes: number) => bytes >= 1024 ** 2 ? (bytes / 1024 ** 2).toFixed(1) + ' MiB'
  : bytes >= 1024 ? (bytes / 1024).toFixed(1) + ' KiB' : bytes + ' B'

export function UploadDialog({ info, close, analyze, reload, discard, open, message }: Basic & {
  reload: () => Promise<void>; discard: (id: string) => Promise<void>
  open: (id: string) => void; message: string
}) {
  const [pending, setPending] = useState(false)
  const [drag, setDrag] = useState(false)
  const [sheets, setSheets] = useState<Sheets>()
  const [error, setError] = useState(message)
  const [remove, setRemove] = useState('')
  const [question, setQuestion] = useState('')
  const chosen = useRef<File | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const infoFiles = info.files!
  async function withStatus(job: () => Promise<void>) {
    if (pending) return
    setError('')
    setDrag(false)
    setPending(true)
    try { await job() } catch (e) { setError((e as Error).message) } finally { setPending(false) }
  }
  async function submit(files: FileList | null, index?: number) {
    if (index == null) chosen.current = files?.item(0) || null
    if (files && files.length > 1) { setError('Choose one file at a time.'); return }
    const file = chosen.current
    if (!file) return
    if (file.size > infoFiles.maxBytes || !file.size) { setError('Choose a non-empty file up to 8 MiB.'); return }
    await withStatus(async () => {
      const result = await request<FileProfile | Sheets>(info, '', file, {
        'X-File-Name': encodeURIComponent(file.name),
        ...(index == null ? {} : { 'X-File-Sheet': String(index) }),
      })
      if ('chooseSheet' in result) { setSheets(result); return }
      await reload()
      analyze({ uploadId: result.id, scope: 'all', question: question.trim() })
    })
  }
  return (
    <Dialog title={sheets ? 'Choose a table' : 'Upload data'} close={close} locked={pending}>
      <div className="fileBody">
        {sheets ? (
          <>
            <p className="fileLead">{sheets.name}</p>
            <p>Choose a visible sheet or a records array to analyze.</p>
            <div className="sheetList">
              {sheets.sheets.map((sheet, i) => (
                <button key={i} disabled={pending} onClick={() => submit(null, i)}>
                  <Table2 /> <span>{sheet}</span><ChevronRight />
                </button>
              ))}
            </div>
            <button onClick={() => { setSheets(undefined); setError('') }} disabled={pending}><ArrowLeft /> Choose another file</button>
          </>
        ) : (
          <>
            <p className="fileLead">Choose a table to get an interactive figure.</p>
            <p>ScholarLens checks the fields, selects a calculation and tests the result in three screen sizes.</p>
            <input className="fileInput" type="file" ref={input} aria-label="Dataset file"
              accept=".csv,.tsv,.json,.xls,.xlsx" disabled={pending}
              onChange={e => { void submit(e.currentTarget.files); e.currentTarget.value = '' }} />
            <button className={'dropArea' + (drag ? ' drag' : '')} disabled={pending} aria-label="Choose file"
              onClick={() => input.current?.click()}
              onDragOver={e => { e.preventDefault(); setDrag(true) }}
              onDragLeave={() => setDrag(false)}
              onDrop={e => { e.preventDefault(); setDrag(false); if (!pending) void submit(e.dataTransfer.files) }}>
              <FileUp />
              <b>Drop a file or <u>browse</u></b>
              <span>CSV, TSV, Excel (.xlsx, .xls) or JSON · Up to 8 MiB</span>
            </button>
            <label className="fileLabel">Analysis question <span>Optional</span>
              <input value={question} onChange={e => setQuestion(e.target.value)} maxLength={600}
                placeholder="For example, compare average cost by region" disabled={pending} />
            </label>
            <p className="fileHelp">Leave blank for automatic analysis. For a specific view, enter field names and a method before choosing a file.</p>
          </>
        )}
        {pending && <p className="filePending" role="status"><LoaderCircle className="spin" /> Working locally…</p>}
        {error && <p className="fileAlert" role="alert">{error}</p>}
        <div className="privacy"><LockKeyhole /><p>Processed on this computer. No API key or model call. Data stays in server memory until removed or the server stops.</p></div>
        {!!infoFiles.active.length && !sheets && (
          <section className="fileList">
            <h3>In this session</h3>
            {infoFiles.active.map(f => {
              const latest = info.runs.find(r => r.fileId === f.id)
              return (
                <div key={f.id}>
                  <button className="fileName" disabled={pending} onClick={() => latest ? open(latest.id)
                    : analyze({ uploadId: f.id, scope: 'all', question: question.trim() })}>
                    <FileSpreadsheet />
                    <span><b>{f.name}</b><span>{f.sheet && f.sheet + ' · '}{f.count.toLocaleString()} rows · {size(f.size)} · {latest ? 'Open latest' : 'Analyze'}</span></span>
                  </button>
                  {remove === f.id ? (
                    <div className="confirmFile">
                      <p>Remove the file and its {f.versions} saved {f.versions === 1 ? 'study' : 'studies'} from memory?</p>
                      <button onClick={() => setRemove('')} disabled={pending}>Keep</button>
                      <button className="danger" disabled={pending} onClick={() => withStatus(async () => {
                        await request(info, '/remove', { uploadId: f.id })
                        setRemove('')
                        await discard(f.id)
                      })}>Remove file</button>
                    </div>
                  ) : <button className="icon" aria-label={'Remove ' + f.name} disabled={pending}
                    onClick={() => setRemove(f.id)}><Trash2 /></button>}
                </div>
              )
            })}
          </section>
        )}
      </div>
    </Dialog>
  )
}
type FigureSummary = Pick<Study, 'caption' | 'file' | 'id' | 'method' | 'network'>
type FileView = FigureSummary & { file: FileStudy }

export function selectedRows(file: FileStudy, selection: Selection) {
  const seen = new Set<number>()
  for (const [k, items] of Object.entries(selection)) {
    for (const id of items) for (const row of file.members[k]?.[id] ?? []) seen.add(row)
  }
  return seen.size
}

export function FileOverview({ file, marks, edit, rows }: {
  file: FileStudy; marks: number; edit: () => void; rows: () => void
}) {
  return (
    <section className="fileSummary">
      <div className="minihead"><Database /> Local dataset</div>
      <strong>{file.name}</strong>
      <p>{file.sheet && file.sheet + ' · '}{file.count.toLocaleString()} rows · {file.fields.length} fields</p>
      <div className="fileRule" />
      <b>{file.method}</b>
      <p>{file.reason}</p>
      <button onClick={edit}><SlidersHorizontal /> Methods and fields <ChevronRight /></button>
      <button onClick={rows}><Table2 /> {marks ? 'Inspect selection' : 'View source rows'} <ChevronRight /></button>
      {!!file.warnings.length && <details className="fileWarnings">
        <summary>Notes and limits ({file.warnings.length})</summary>
        <ul>{file.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
      </details>}
    </section>
  )
}

function SourceRows({ query, study, selection, locate, excluded }: {
  excluded: boolean;
  query: FileQuery; study: FileView; selection: Selection; locate: (s: Selection) => void
}) {
  const file = study.file
  const marks = count(selection)
  const [scope, setScope] = useState<Scope>(excluded ? 'excluded' : marks ? 'selected' : 'current')
  const [offset, setOffset] = useState(0)
  const [data, setData] = useState<Page>()
  const [error, setError] = useState('')
  const [find, setFind] = useState('')
  useEffect(() => {
    let active = true
    setData(undefined)
    setError('')
    query<Page>('/rows', {
      uploadId: file.id, study: study.id, offset, scope, selection: scope === 'selected' ? selection : {},
    }).then(page => { if (active) setData(page) }).catch(e => { if (active) setError(e.message) })
    return () => { active = false }
  }, [query, file.id, study.id, selection, offset, scope])
  function linked(index: number) {
    // Prefer the most specific result. In an edge list this is the link, not both endpoints.
    const rows = Object.entries(file.members).flatMap(([table, groups]) =>
      groups.flatMap((ids, i) => ids.includes(index) ? [{ table, i, count: ids.length }] : []))
    return rows.sort((a, b) => a.count - b.count || Number(b.table === study.network?.edges)
      - Number(a.table === study.network?.edges))[0]
  }
  const columns = (data?.columns || []).map((name, i) => ({ name, i }))
    .filter(c => c.name.toLocaleLowerCase().includes(find.toLocaleLowerCase().trim()))
  return (
    <div className="fileBody">
      <div className="fieldGrid">
        <label className="fileLabel">Show rows
          <select aria-label="Show rows" value={scope} onChange={e => { setScope(e.target.value as Scope); setOffset(0) }}>
            {!!marks && <option value="selected">From selected marks</option>}
            <option value="current">In this analysis ({file.facts.scope})</option>
            <option value="used">Used in results ({file.facts.used})</option>
            <option value="excluded">Excluded ({file.facts.excluded})</option>
            <option value="all">All file rows ({file.count})</option>
          </select>
        </label>
        <label className="fileLabel">Find columns
          <input type="search" value={find} onChange={e => setFind(e.target.value)} placeholder="Column name" />
        </label>
      </div>
      {error && <p role="alert" className="fileAlert">{error}</p>}
      {!data && !error && <p role="status">Reading source rows…</p>}
      {data && <>
        <p className="fileHelp">Original {data.locator} numbers start at 1{data.locator === 'record'
          ? ', including the header and blank records. Quoted newlines are part of one record'
          : data.locator === 'row' ? ' in the chosen sheet' : ' in the selected array'}.
          Select a highlighted number to find its mark.</p>
        {study.network && <p className="fileHelp">For a selected endpoint, these are its incident records. Community and betweenness use the full network in scope.</p>}
        {data.total > 0 && columns.length > 0 ? (
          <div className="sourceTable" tabIndex={0} aria-label="Source records">
            <table>
              <thead><tr><th>{label(data.locator)}</th>{columns.map(c => <th key={c.i}>{c.name}</th>)}</tr></thead>
              <tbody>{data.rows.map(row => {
                const mark = linked(row.index)
                return (
                  <tr key={row.index}>
                    <td>{mark ? <button className="pickrow" aria-label={'Show mark for ' + data.locator + ' ' + row.position}
                      onClick={() => locate({ [mark.table]: [mark.i] })}>{row.position} <ArrowRight /></button> : row.position}</td>
                    {columns.map(c => {
                      const v = row.values[c.i]
                      return <td key={c.i}>{v == null || v === '' ? <em>Empty</em> : String(v)}</td>
                    })}
                  </tr>
                )
              })}</tbody>
            </table>
          </div>
        ) : <p className="fileBlank">{data.total ? 'No matching columns' : 'No rows in this group'}</p>}
        {data.total > 0 && <div className="sourcePaging">
          <button disabled={offset === 0} onClick={() => setOffset(offset - 20)}><ArrowLeft /> Previous</button>
          <span>{offset + 1}–{offset + data.rows.length} of {data.total.toLocaleString()}</span>
          <button disabled={offset + data.rows.length >= data.total} onClick={() => setOffset(offset + 20)}>Next <ArrowRight /></button>
        </div>}
      </>}
    </div>
  )
}

const kinds = ['number', 'date', 'category', 'identifier', 'text']
const keys = ['x', 'y', 'z'] as const

function compatible(field: FileField, need: string) {
  const type = need.replace('?', '')
  return field.valid > 0 && (type === 'label' || field.kind === type) && (type !== 'category' || field.distinct <= 8)
}

function Fields({ profile, change, disabled }: {
  profile: FileProfile; change: (i: number, type: string) => void; disabled: boolean
}) {
  return (
    <details className="typeEditor">
      <summary>Field types and missing values ({profile.fields.length})</summary>
      <p className="fileHelp">Counts refer to the entire file or sheet. Changing a type refreshes the suggested method. Original cells stay unchanged.</p>
      {profile.fields.map(f => (
        <div key={f.index}>
          <div>
            <b>{f.name}</b>
            <p>{f.distinct.toLocaleString()} distinct · {f.missing.toLocaleString()} missing
              {f.invalid > 0 && ' · ' + f.invalid + ' invalid'}</p>
            {f.min != null && <p>{String(f.min)} – {String(f.max)} {f.unit}</p>}
            {f.note && <p>{f.note}</p>}
          </div>
          <select aria-label={'Type for ' + f.name} disabled={disabled || f.kind === 'empty'}
            value={profile.config.types?.[String(f.index)] || ''}
            onChange={e => change(f.index, e.target.value)}>
            <option value="">Auto · {label(f.inferred)}</option>
            {kinds.map(k => <option key={k} value={k}>{label(k)}</option>)}
          </select>
        </div>
      ))}
    </details>
  )
}

export function FilePanel({ query, study, selection, startRows, excluded, close, analyze, locate }: Omit<Basic, 'info'> & {
  query: FileQuery
  excluded: boolean;
  study: FigureSummary; selection: Selection; startRows: boolean; locate: (s: Selection) => void
}) {
  const file = study.file!
  const marks = count(selection)
  const [rows, showRows] = useState(startRows)
  const [profile, setProfile] = useState<FileProfile>(file)
  const [config, setConfig] = useState(file.config)
  const [scope, setScope] = useState<FileJob['scope']>(marks ? 'selected' : 'current')
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const choice = profile.choices.find(c => c.method === config.method)!
  const roles = choice.roles.filter((_, i) => !(config.stat === 'count' && i === 1))
  const bindings = roles.map((_, i) => config[keys[i]]).filter(n => n != null)
  const unique = new Set(bindings).size === bindings.length
  const complete = roles.every(([, need], i) => config[keys[i]] != null || need.endsWith('?'))
  async function change(i: number, type: string) {
    if (busy) return
    const types = { ...config.types }
    if (type) types[String(i)] = type
    else delete types[String(i)]
    setBusy(true)
    setMessage('')
    try {
      const next = await query<FileProfile>('/profile', { uploadId: file.id, types })
      setProfile(next)
      setConfig(next.config)
    } catch (e) { setMessage((e as Error).message) } finally { setBusy(false) }
  }
  function selectMethod(method: string) {
    const defaults = profile.choices.find(c => c.method === method)!.defaults
    setConfig({ ...defaults, types: config.types })
  }
  function run() {
    const next = { ...config }
    if (config.stat === 'count') next.y = null
    analyze({ uploadId: file.id, config: next, scope, parent: study.id, selection: scope === 'selected' ? selection : {} })
  }
  return (
    <Dialog title="File analysis" close={close} wide={rows} locked={busy}>
      <div className="fileIdentity">
        <FileSpreadsheet />
        <div><strong>{file.name}</strong><p>{file.sheet && file.sheet + ' · '}{file.count.toLocaleString()} rows · {file.fields.length} fields · {size(file.size)}</p></div>
      </div>
      <div className="fileTabs">
        <button aria-pressed={!rows} onClick={() => showRows(false)}><SlidersHorizontal /> Analysis</button>
        <button aria-pressed={rows} onClick={() => showRows(true)}><Table2 /> Source rows</button>
      </div>
      {rows ? (
        <SourceRows query={query} study={study as FileView} selection={selection} locate={locate} excluded={excluded} />
      ) : (
        <>
          <div className="fileBody">
            <div className="fileWhy"><b>Current result</b><p>{study.caption}</p>
              <p>{study.method}</p>
              {file.matches.length > 0 && <p>Matched terms · {file.matches.join(', ')}</p>}
            </div>
            {!!file.warnings.length && <details className="fileWarnings">
              <summary>Notes and limits ({file.warnings.length})</summary>
              <ul>{file.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
            </details>}
            <label className="fileLabel">Analysis method
              <select aria-label="Analysis method" value={config.method} onChange={e => selectMethod(e.target.value)} disabled={busy}>
                {profile.choices.map(opt => <option key={opt.method} value={opt.method}>{opt.label}</option>)}
              </select>
            </label>
            <p className="fileHelp">{keys.some(k => (config[k] ?? null) !== (choice.defaults[k] ?? null))
              ? 'Using your column choices. Check the calculation and rows below.'
              : choice.reason}</p>
            <div className="fieldGrid">
              {roles.map(([title, need], i) => {
                const key = keys[i]
                const optional = need.endsWith('?')
                return (
                  <label key={key} className="fileLabel">{title}
                    <select aria-label={title} disabled={busy} value={config[key] ?? ''}
                      onChange={e => setConfig({ ...config, [key]: e.target.value === '' ? null : Number(e.target.value) })}>
                      {(optional || config[key] == null) && <option value="">{optional ? 'None' : 'Choose a column'}</option>}
                      {profile.fields.filter(f => compatible(f, need)).map(f => (
                        <option key={f.index} value={f.index}>{f.name}</option>
                      ))}
                    </select>
                  </label>
                )
              })}
              {choice.stats.length > 0 && (
                <label className="fileLabel">Calculation
                  <select aria-label="Calculation" disabled={busy} value={config.stat || ''} onChange={e => {
                    const stat = e.target.value
                    setConfig({ ...config, stat, y: stat === 'count' ? null : config.y ?? choice.defaults.y })
                  }}>
                    {choice.stats.filter(stat => stat === 'count' || profile.fields.some(f => f.kind === 'number'))
                      .map(stat => <option key={stat} value={stat}>{label(stat)}</option>)}
                  </select>
                </label>
              )}
              {!!choice.focus?.length && (
                <label className="fileLabel">Highlight
                  <select aria-label="Highlight" disabled={busy} value={config.focus || choice.focus[0]}
                    onChange={e => setConfig({ ...config, focus:e.target.value })}>
                    {choice.focus.map(k => <option key={k} value={k}>{label(k)}</option>)}
                  </select>
                </label>
              )}
              {choice.roles[0][1] === 'date' && (
                <label className="fileLabel">Time period
                  <select disabled={busy} value={config.period || 'auto'} onChange={e => setConfig({ ...config, period:e.target.value })}>
                    {['auto', 'day', 'month', 'year'].map(k => <option key={k} value={k}>{label(k)}</option>)}
                  </select>
                </label>
              )}
              <label className="fileLabel">Rows to analyze
                <select aria-label="Rows to analyze" disabled={busy} value={scope} onChange={e => setScope(e.target.value as FileJob['scope'])}>
                  {!!marks && <option value="selected">Selected ({selectedRows(file, selection)})</option>}
                  <option value="current">Current ({file.facts.scope})</option>
                  {file.facts.scope !== file.count && <option value="all">Entire file ({file.count})</option>}
                </select>
              </label>
            </div>
            {(!unique || !complete) && <p className="fileAlert">Use distinct columns for each required role.</p>}
            <Fields profile={profile} change={change} disabled={busy} />
            {message && <p role="alert" className="fileAlert">{message}</p>}
            <details className="fileHash"><summary>File details</summary>
              <p>{file.format.toUpperCase()} · {file.encoding || 'Workbook'} · {file.locator} positions start at 1</p>
              <p>SHA-256</p><code>{file.digest}</code>
              <p>Blank cells, NA, N/A, null, NaN, NaT, None, #N/A, 缺失, 无数据 and 未填 are treated as missing.</p>
            </details>
          </div>
          <div className="fileActions">
            <button disabled={busy} onClick={() => { setConfig(file.config); setProfile(file); setMessage('') }}>Reset choices</button>
            <button className="filePrimary" onClick={run} disabled={busy || !complete || !unique}>
              {busy ? <LoaderCircle className="spin" /> : <Layers />} Run analysis
            </button>
          </div>
        </>
      )}
    </Dialog>
  )
}
