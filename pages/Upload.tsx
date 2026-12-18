import { useRef, useState } from 'react'
import { ArrowUpFromLine, ArrowRight, FileUp, LockKeyhole, MessageSquareText, X } from 'lucide-react'
import { Mode } from './Agents'
import { previewOnly } from './live'
import { Examples } from './examples'

export function Upload({question, ask, choose, sample, disabled, pending, cancel, live}: {
  live:boolean
  question: string; ask: (q: string) => void; choose: (file: File) => void;
  sample: (name: string) => void; disabled: boolean; pending?: File; cancel: () => void
}) {
  const preview = live && previewOnly
  const picker = useRef<HTMLInputElement>(null)
  const [hover, setHover] = useState(false)
  return <main className="landing">
    <div className="intro">
      <Mode live={live} disabled={disabled || !!pending} />
      <h1>{preview?'Explore file analysis':live?'Ask about your data':'Explore your data'}</h1>
      <p>{preview?'Live access is private. Preview your field summary here or explore a recorded run below.':
        live?'Four agents plan and review an interactive figure. Your browser calculates every value.':
        'Rule-based analysis runs in your browser. No model calls or file uploads to a server.'}</p>
    </div>
    <section className="uploadPanel" aria-label="Choose a dataset">
      <input type="file" aria-label="Choose data file" hidden ref={picker} accept=".csv,.tsv,.xlsx,.xls,.json"
        onChange={e => {
          const file = e.currentTarget.files?.[0]
          e.currentTarget.value = ''
          if (file) choose(file)
        }} />
      <div className={'drop' + (hover ? ' over' : '')}
        onDragOver={e => { e.preventDefault(); if (!disabled) setHover(true) }}
        onDragLeave={e => { if (!(e.relatedTarget instanceof Node && e.currentTarget.contains(e.relatedTarget))) setHover(false) }}
        onDrop={e => {
          e.preventDefault(); setHover(false)
          const file = e.dataTransfer.files[0]
          if (!disabled && file) choose(file)
        }}>
        {pending ? <div className="queued">
          <FileUp /><b>{pending.name}</b>
          <p>Preparing the analysis engine. Your file will open automatically.</p>
          <button onClick={cancel} className="secondary"><X /> Cancel</button>
        </div> : <button className="pick" disabled={disabled} onClick={() => picker.current?.click()}>
          <span className="uploadSymbol"><ArrowUpFromLine /></span>
          <strong>{hover ? 'Release to explore' : 'Drop your file here'}</strong>
          <span className="formats">CSV, TSV, Excel or JSON <i>·</i> Up to 8 MiB</span>
          <span className="primary">Choose file</span>
        </button>}
      </div>
      <label className="question" htmlFor="starter"><MessageSquareText />
        <input value={question} id="starter" aria-label="Optional question" disabled={disabled}
          placeholder="Ask a question about your table" autoComplete="off" spellCheck={false} maxLength={600}
          onChange={e => ask(e.target.value)} />
        <small>Optional</small>
      </label>
    </section>
    <p className="privacyLine"><LockKeyhole />{preview?'Nothing is sent. You can analyze the file on this device after the preview.':live?'Access code required. Review the field summary before sharing it with gpt-6.2-sol.':'Your file stays in this browser tab.'}</p>
    <Examples open={sample} disabled={disabled || !!pending} replays={preview}/>
    {live && !preview && <div className="runShortcut"><a href="#file-run/csv">Explore recorded file analyses <ArrowRight/></a></div>}
  </main>
}
