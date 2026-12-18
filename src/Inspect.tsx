import React, { useState, useEffect } from 'react'
import { Clipboard, Download, X, ExternalLink, Database, ArrowRight, History } from 'lucide-react'
import { entries, get, label, saveFile } from './types'
import { EvidenceMetrics, Missing } from './Review'
import { TableSample } from './LiveRun'
import { GateReport } from './GateReport'
import type { Row, Step, Study, Info, Selection, Design } from './types'
function Decision({ design }: { design: Design }) {
  return (
    <div className="decision">
      <strong>{design.selected}</strong>
      <p>{design.rationale}</p>
      <details>
        <summary>Considered options ({design.options.length})</summary>
        {design.options.map((item) => (
          <div key={item.name}>
            <b>{item.name}</b> · {item.name === design.selected ? 'Chosen' : 'Not chosen'}
            <p>{item.basis}</p>
            {item.rejection && <p>{item.rejection}</p>}
          </div>
        ))}
      </details>
    </div>
  )
}

function Timeline({ steps }: { steps: Step[] }) {
  return (
    <div className="timeline">
      {steps.map((e, i) => (
        <article key={i}>
          <small>
            {e.role} · {e.seconds}s
          </small>
          <strong>{e.action}</strong>
          {e.design ? <Decision design={e.design} /> : <p>{e.detail}</p>}
          {e.measurement && (
            <small>
              {e.measurement.rows} rows
              {e.measurement.seed != null && <> · Seed {e.measurement.seed}</>}
              {e.measurement.groups != null && <> · {e.measurement.groups} groups</>}
              {e.measurement.count != null && <> · Count {e.measurement.count}</>}
              {e.measurement.modularity != null && <> · Modularity {e.measurement.modularity.toFixed(4)}</>}
              {e.measurement.elapsed_ms != null && <> · {e.measurement.elapsed_ms} ms</>}
              {e.measurement.warning && <p>{e.measurement.warning}</p>}
            </small>
          )}
          {e.stage && <small>Target · {e.stage}</small>}
          {e.preview && <TableSample step={e} />}
          {e.sql && <details><summary>Inspect SQL</summary>
            {Object.entries(e.sql).map(([k,v])=><pre key={k}>{k}{'\n'}{v}</pre>)}</details>}
          {e.source_preview && <details><summary>JavaScript excerpt · {e.code_hash}</summary>
            <pre>{e.source_preview}</pre></details>}
          {e.gate && <GateReport gate={e.gate} checks={e.checks} contract={e.contract} />}
          {e.checks?.design && (
            <div className="observations">
              {e.checks.design.coverage.map((c) => (
                <div key={c.table}>{label(c.table)} · {c.rows} rows · {c.tag}</div>
              ))}
              {!!e.checks.design.calls.length && <div>Observed calls · {e.checks.design.calls.join(', ')}</div>}
              {e.checks.design.groups != null && (
                <div>Hierarchy · {e.checks.design.groups} groups · {e.checks.design.leaves} leaves</div>
              )}
            </div>
          )}
        </article>
      ))}
    </div>
  )
}
function Stage({ name, title, count, children, expanded = false }: {
  name: string
  title: string
  count: React.ReactNode
  children: React.ReactNode
  expanded?: boolean
}) {
  return (
    <details className="activity-stage" open={expanded}>
      <summary>
        <strong>{title}</strong>
        <span lang="zh">{name}</span>
        <small>{count}</small>
      </summary>
      <div>{children}</div>
    </details>
  )
}

export function Activity({ steps, study }: { steps: Step[]; study?: Study }) {
  const design = study?.design ?? [...steps].reverse().find((e) => e.design)?.design
  const analysis = steps.filter((e) => e.role === 'Analyst')
  const checks = study?.checks ?? [...steps].reverse().find((e) => e.checks)?.checks
  const contract = study?.contract ?? [...steps].reverse().find(e=>e.contract)?.contract
  const repairs = steps.filter((e) => e.stage != null)
  const gate = study?.gate ?? [...steps].reverse().find(e=>e.gate)?.gate
  const hasRecord = !!study && !!checks?.metric_version && !!design
  const outputs = analysis.filter((e) => e.measurement)
  return (
    <>
      <div className="activity-sections">
        <Stage title="Design choice" name="设计选择" count={design ? design.options.length + ' options' : <Missing />}
          expanded={!!design}>
          {design ? <Decision design={design} /> : <Missing />}
        </Stage>
        <Stage title="Computation" name="计算" count={outputs.length ? outputs.length + (outputs.length === 1 ? ' operation' : ' operations') :
          analysis.length ? analysis.length + ' events' : <Missing />}>
          {analysis.length ? <Timeline steps={analysis} /> : <Missing />}
        </Stage>
        <Stage title="Verification" name="验证指标"
          count={checks?.views?.length ? checks.views.length + ' sizes' : <Missing />}>
          <GateReport gate={gate} checks={checks} contract={contract} />
          <EvidenceMetrics checks={checks} />
        </Stage>
        <Stage title="Repairs" name="修复"
          count={repairs.length || (hasRecord ? 'None' : <Missing />)}>
          {repairs.length ? <Timeline steps={repairs} /> :
           hasRecord ? 'No repairs requested.' : <Missing />}
        </Stage>
      </div>
      {study?.elapsed_ms && <details className="runTiming">
        <summary>Stage timings · seconds</summary>
        {Object.entries(study.elapsed_ms).map(([k,ms])=><div key={k}>{k} · {(ms/1000).toFixed(2)} s</div>)}
      </details>}
      <details className="activity-log" open={!study}>
        <summary>Event log · {steps.length} steps</summary>
        <Timeline steps={steps} />
      </details>
    </>
  )
}

function Table({
  rows,
  onPick,
  indices = [],
}: {
  rows: Row[]
  onPick?: (i: number) => void
  indices?: number[]
}) {
  const [offset, set] = useState(0)
  if (!rows.length) return <p>No rows</p>
  return (
    <>
      <div className="scrolltable">
        <table>
          <thead>
            <tr>
              {onPick && <th>Row</th>}
              {Object.keys(rows[0]).map((k) => (
                <th key={k}>{label(k)}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(offset, offset + 60).map((r, i) => (
              <tr key={i} className={indices.includes(i + offset) ? 'rowPicked' : ''}>
                {onPick && (
                  <td>
                    <button
                      className="pickrow"
                      onClick={() => onPick(i + offset)}
                      aria-label={'Select row ' + (i + offset + 1)}
                    >
                      {i + offset + 1} <ArrowRight />
                    </button>
                  </td>
                )}
                {Object.keys(rows[0]).map((k) => (
                  <td key={k}>{String(r[k] ?? '—')}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > 60 && (
        <div className="toolbar">
          <button onClick={() => set(offset - 60)} disabled={!offset}>
            Previous
          </button>
          {offset + 1}–{Math.min(offset + 60, rows.length)} of {rows.length}
          <button onClick={() => set(offset + 60)} disabled={offset + 60 >= rows.length}>
            Next
          </button>
        </div>
      )}
    </>
  )
}
function Code({ name, body }: { name: string; body: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <>
      <h3>
        {name}{' '}
        <button
          onClick={() => {
            navigator.clipboard.writeText(body)
            setCopied(true)
          }}
        >
          <Clipboard size={15} />
          {copied ? 'Copied' : 'Copy'}
        </button>
      </h3>
      <pre>{body}</pre>
    </>
  )
}
function Evidence({ stud, selection }: { stud: Study; selection: Selection }) {
  const rows = entries(selection, stud.tables),
    [papers, setPapers] = useState<Row[]>([]),
    [done, setDone] = useState(false)
  const sources = (stud.lineage || []).flatMap((l) =>
    (selection[l.table] || []).map((i) => ({ ...l, index: i, ref: l.rows[i] })),
  )
  const linkedRows = sources.flatMap(({ source, edges, ref }) => [
    ...ref.indexes.map((i) => stud.tables[source][i]),
    ...(edges ? (ref.incident || []).map((i) => stud.tables[edges][i]) : []),
  ])
  const ids = Array.from(new Set(JSON.stringify([...rows, ...linkedRows]).match(/W[0-9]{5,}/g) || []))
  useEffect(() => {
    setDone(false)
    setPapers([])
    get<Row[]>('/api/papers?ids=' + ids.slice(0, 500).join(',')).then((r) => {
      setPapers(r)
      setDone(true)
    })
  }, [stud.id, ids.join(',')])
  return (
    <>
      <h3>Selected records · {rows.length}</h3>
      {rows.length > 50 && <p>First 50 shown</p>}
      {rows.slice(0, 50).map((r, i) => (
        <dl key={i}>
          {Object.entries(r).map(([k, x]) => (
            <React.Fragment key={k}>
              <dt>{label(k)}</dt>
              <dd>{String(x ?? '—')}</dd>
            </React.Fragment>
          ))}
        </dl>
      ))}
      {!!sources.length && (
        <details className="lineage">
          <summary>Calculation sources ({sources.length})</summary>
          <p>Row numbers follow the Data panel and start at 1.</p>
          {sources.slice(0, 50).map(({ op, table, source, edges, ref, context, index }) => (
            <div key={table + op + index}>
              <b>{op}</b> · {table} #{index + 1}
              <p>Input · {source} · {ref.indexes.map((i) => i + 1).join(', ')}</p>
              {edges && <p>Incident rows · {edges} · {ref.incident?.map((i) => i + 1).join(', ') || 'None'}</p>}
              {context && <p>Calculation scope · {context}</p>}
            </div>
          ))}
          {sources.length > 50 && <p>First 50 shown. Export the analysis for all sources.</p>}
        </details>
      )}
      <h3>Linked papers {done && ' · ' + papers.length}</h3>
      {done && !papers.length && (
        <p>
          No paper IDs are attached to these rows. Ask for the underlying publications in your next
          question.
        </p>
      )}
      {ids.length > 500 && <p>Showing at most 500 publications.</p>}
      {papers.map((p) => (
        <a
          className="record"
          key={p.paper_id}
          href={'https://openalex.org/' + p.paper_id}
          target="_blank"
          rel="noreferrer"
        >
          <small>
            {p.year} · {p.paper_id}
          </small>
          {p.title}
          <ExternalLink size={14} />
        </a>
      ))}
    </>
  )
}
export function Inspect({
  type,
  close,
  info,
  stud,
  select,
  steps,
  open,
  onPick,
}: {
  onPick: (s: Selection) => void
  type: string
  close: () => void
  info: Info
  stud?: Study
  select: Selection
  steps: Step[]
  open: (id: string) => void
}) {
  const d = info.dataset
  const [name, set] = useState('')
  const current = stud && (stud.tables[name] ? name : Object.keys(stud.tables)[0])
  return (
    <div className="veil" onClick={close}>
      <aside
        className="drawer"
        role="dialog"
        aria-label={type}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="drawerhead">
          <h2>{type}</h2>
          <button className="icon" aria-label="Close" onClick={close} autoFocus>
            <X />
          </button>
        </div>
        <div className="drawerbody">
          {type === 'Data source' && (
            <>
              <small>OpenAlex · CC0</small>
              <h2>IEEE Transactions on Visualization and Computer Graphics</h2>
              <p>
                Articles recorded by OpenAlex with TVCG DOI prefix, published from 2019 to 2024.
                Snapshot taken {d.retrieved.slice(0, 10)}. Results describe this subset.
              </p>
              <dl>
                {Object.entries(d.counts).map(([k, v]) => (
                  <React.Fragment key={k}>
                    <dt>{label(k)}</dt>
                    <dd>{v.toLocaleString()}</dd>
                  </React.Fragment>
                ))}
              </dl>
              <h3>Coverage by year</h3>
              <Table rows={d.years.map(([year, papers]) => ({ year, papers }))} />
              <h3>Method</h3>
              <p>
                Works and author credits are deduplicated by OpenAlex IDs. Home institutions use the
                largest number of distinct papers over the full snapshot. The lowest institution ID
                resolves ties. Unreported affiliations can undercount collaboration. Missing author
                IDs are excluded from author statistics.
              </p>
              <p>
                Reference links may point outside the sample. Citation totals reflect the retrieval
                date. Author identity resolution depends on OpenAlex.
              </p>
              <Code name="Snapshot SHA-256" body={d.sha256} />
              <Code name="Acquisition" body={JSON.stringify(d.params, null, 2)} />
            </>
          )}
          {type === 'History' && (
            <>
              <p>
                Return to an earlier analysis to start a new branch. Recorded studies contain saved model outputs.
                Mock studies use scripted responses.
              </p>
              {info.runs.map((r) => (
                <button
                  key={r.id}
                  className={'version ' + (r.id === stud?.id ? 'current' : '')}
                  onClick={() => open(r.id)}
                >
                  <History size={17} />
                  <span>
                    {r.title}
                    <small>
                      {r.fileName || (r.mock ? 'Mock study' : r.example ? 'Recorded study' : 'Local analysis')} ·{' '}
                      {new Date(r.created * 1000).toLocaleString()}
                    </small>
                    {r.parent && (
                      <small>From {info.runs.find((b) => b.id === r.parent)?.title}</small>
                    )}
                  </span>
                  <ArrowRight size={17} />
                </button>
              ))}
            </>
          )}
          {type === 'Activity' && (
            <>
              {stud && !steps.length && (
                <p>
                  {stud.mock && !stud.linkedFrom
                    ? 'Mock study · ' + stud.scripted_calls + ' scripted responses'
                    : stud.model} · {stud.calls} calls · {stud.tokens.toLocaleString()} tokens
                </p>
              )}
              <Activity steps={steps.length ? steps : stud?.history || []} study={steps.length ? undefined : stud} />
              {stud && !steps.length && !!stud.trace?.length && (
                <details className="lineage">
                  <summary>Execution trace</summary>
                  <Code name="Run metadata" body={JSON.stringify(stud.trace, null, 2)} />
                </details>
              )}
              {stud && !steps.length && (
                <Code name="Browser checks" body={JSON.stringify(stud.checks, null, 2)} />
              )}
            </>
          )}
          {stud && !stud.file && type === 'Evidence' && <Evidence stud={stud} selection={select} />}
          {stud && type === 'Data' && current && (
            <>
              <small>Data version · {stud.fingerprint}</small>
              <p>{stud.method}</p>
              <div className="tabs">
                {Object.entries(stud.tables).map(([t, r]) => (
                  <button key={t} className={t === current ? 'active' : ''} onClick={() => set(t)}>
                    {label(t)} · {r.length}
                  </button>
                ))}
              </div>
              <p className="tiptext">
                Select a row by number to find it in the figure or ask a follow-up question.
              </p>
              <Table
                key={current}
                rows={stud.tables[current]}
                indices={select[current]}
                onPick={(i) => {
                  onPick({ [current]: [i] })
                  close()
                }}
              />
              <button
                className="secondary"
                onClick={() =>
                  saveFile(current + '.json', JSON.stringify(stud.tables[current], null, 2))
                }
              >
                <Download /> Save table
              </button>
            </>
          )}
          {stud && type === 'Code' && (
            <>
              <small>
                {stud.model} · {stud.id}
              </small>
              <p>{stud.algorithm}</p>
              <p>{stud.file && stud.libraries
                ? Object.entries(stud.libraries).map(([alias, v]) => alias + ' ' + v).join(' · ')
                : 'D3 7.9.0 · Observable Plot 0.6.17'}</p>
              {stud.file && <>
                <Code name="Local calculation" body={JSON.stringify(stud.file.config, null, 2)} />
                <Code name="Mark and scale settings" body={JSON.stringify(stud.design?.grammar, null, 2)} />
              </>}
              {stud.displayRevision && (
                <p>Display revised in run {stud.displayRevision.id}. See Activity for both runs.</p>
              )}
              {!Object.keys(stud.queries).length && stud.parent && (
                <button className="secondary" onClick={() => open(stud.parent!)}>
                  <Database /> View source analysis <ArrowRight />
                </button>
              )}
              {Object.entries(stud.queries).map(([k, s]) => (
                <Code key={k} name={k + ' · SQL'} body={s} />
              ))}
              {!!stud.operators?.length && (
                <Code name="Declared operators" body={JSON.stringify(stud.operators, null, 2)} />
              )}
              {Object.entries(stud.enrichments || {}).map(([k,q])=>
                <Code key={k} name={k+' · SQL after operators'} body={q} />)}
              <Code name="Visualization · JavaScript" body={stud.code} />
            </>
          )}
        </div>
      </aside>
    </div>
  )
}
