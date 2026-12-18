import { Activity, useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight, BookOpen, CheckCircle2, CircleAlert, Database, Github, History as Clock,
  LoaderCircle, RotateCw, X, LogOut,
} from 'lucide-react'
import { Lens } from '../src/Lens'
import type { FileJob } from '../src/types'
import { empty, Engine } from './client'
import type { Draft, Opened, Published, Result, Status, Workspace } from './client'
import { download, verify } from './figure'
import { AgentDialog } from './Agents'
import { signOut } from './live'
import type { Access, Pending, Profile } from './live'
import { Analysis } from './Analysis'
import { Upload } from './Upload'
import { Recorded } from './Recorded'
import { FileReplay, fileRunFor } from './FileReplay'
import { Exports, Guide, History, Modal } from './Dialogs'
import './style.css'
import '../src/files.css'

type Sheet = {file: File; sheets: string[]}
type Dialog = '' | 'guide' | 'history' | 'export' | 'confirm'
const home = 'https://github.com/xinnylll/ScholarLens/tree/codex/scholarlens-p0'
const workspaceOf = ({files, runs}: Workspace) => ({files, runs})

function FilesApp({visible, live, backTo}: {visible:boolean; live:boolean; backTo:string}) {
  const worker = useRef<Engine | null>(null)
  const [status, setStatus] = useState<Status>({phase: 'loading', message: 'Preparing the analysis engine'})
  const [workspace, update] = useState<Workspace>(empty)
  const [result, setResult] = useState<Result>()
  const [consent, review] = useState<Pending>()
  const [access, remember] = useState<Access>()
  const [busy, stage] = useState('')
  const [message, error] = useState('')
  const [question, ask] = useState('')
  const [sheet, setSheet] = useState<Sheet>()
  const [pending, queue] = useState<File>()
  const [dialog, show] = useState<Dialog>('')
  const [removal, remove] = useState('')
  const [retry, offer] = useState('')
  const running = useRef(false)

  function reset() {
    remember(undefined); review(undefined)
    setResult(undefined); update(empty()); queue(undefined); setSheet(undefined)
    ask(''); error(''); offer(''); remove(''); show('')
  }
  useEffect(() => {
    const engine = new Engine(s => {
      setStatus(s)
      if (s.phase === 'failed') reset()
    })
    worker.current = engine
    // Discard rather than restoring old file contents from a back/forward cache.
    function leave() { engine.dispose(); reset() }
    function resume(e: PageTransitionEvent) { if (e.persisted) engine.start() }
    function prevent(e: DragEvent) { e.preventDefault() }
    window.addEventListener('pagehide', leave)
    window.addEventListener('pageshow', resume)
    window.addEventListener('dragover', prevent)
    window.addEventListener('drop', prevent)
    return () => {
      engine.dispose()
      window.removeEventListener('pagehide', leave)
      window.removeEventListener('pageshow', resume)
      window.removeEventListener('dragover', prevent)
      window.removeEventListener('drop', prevent)
    }
  }, [])

  useEffect(()=>{
    if (!visible) review(undefined)
  },[visible])
  useEffect(()=>{
    if (!access) return
    const timer = setTimeout(()=>remember(undefined), Math.max(0, access.expires-Date.now()))
    return () => clearTimeout(timer)
  },[access])

  async function task(label: string, run: (engine: Engine) => Promise<void>) {
    if (running.current || !worker.current) return
    running.current = true
    stage(label); error(''); show(''); offer('')
    try { await run(worker.current) }
    catch (e) { error(e instanceof Error ? e.message : 'Could not complete this analysis.') }
    finally { stage(''); running.current = false }
  }

  function publish(value: Published) {
    review(undefined); update(workspaceOf(value)); setResult(value.study); ask('')
    window.scrollTo(0, 0)
  }

  async function preview(engine:Engine, job: FileJob, name?:string) {
    const profile = await engine.send<Profile>('disclosure',{job})
    const table = workspace.files.active.find(f=>f.id===job.uploadId)
    review({job, profile, name:name || table?.name || 'Current table'})
  }
  function requestAI(job:FileJob) {
    return task('Preparing a field summary', engine=>preview(engine,job))
  }
  function lock() {
    const old = access
    remember(undefined)
    if (old) void signOut(old).catch(()=>error('Signed out of this tab. The server session will expire automatically.'))
  }
  async function compute(engine: Engine, job: FileJob) {
    stage('Analyzing fields and computing results')
    try {
      const draft = await engine.send<Draft>('prepare', job)
      stage('Checking the figure at three sizes')
      const checked = await verify(draft)
      const value = await engine.send<Published>('publish', checked)
      publish(value)
    } catch (e) {
      await engine.send('cancel').catch(() => {})
      if (job.question || job.parent) offer(job.uploadId)
      throw e
    }
  }
  function analyze(job: FileJob) {
    return task('Preparing the analysis', engine => compute(engine, job))
  }
  function choose(file: File, index?: number) {
    if (!file.size || file.size > workspace.files.maxBytes || !/\.(csv|tsv|xlsx?|json)$/i.test(file.name)) {
      error('Choose a non-empty CSV, TSV, XLSX, XLS or JSON file up to 8 MiB.')
      return
    }
    error('')
    if (status.phase !== 'ready') { queue(file); return }
    setSheet(undefined)
    void task('Reading your table', async engine => {
      const opened = await engine.send<Opened>('open', {name: file.name, sheet: index}, await file.arrayBuffer())
      update(workspaceOf(opened))
      if ('chooseSheet' in opened.result) { setSheet({file, sheets: opened.result.sheets}); return }
      const job:FileJob = {uploadId:opened.result.id, scope:'all', question:question.trim()}
      if (live) await preview(engine,job,file.name)
      else await compute(engine,job)
    })
  }
  useEffect(() => {
    if (pending && status.phase === 'ready' && !busy && !dialog) {
      queue(undefined)
      choose(pending)
    }
  }, [pending, status.phase, busy, dialog])

  function sample(name: string) {
    void task('Opening the example', async () => {
      try {
        const r = await fetch('./browser/examples/' + name, {credentials: 'omit', redirect: 'error'})
        if (!r.ok) throw Error()
        queue(new File([await r.arrayBuffer()], name))
      } catch { throw new Error('This example could not load. Check your connection or choose a file from your device.') }
    })
  }
  function discard(id: string) { remove(id); show('confirm') }
  function confirm() {
    if (!removal) { lock(); reset(); worker.current?.start(); return }
    void task('Removing the table', async engine => {
      const state = await engine.send<Workspace>('remove', {uploadId: removal})
      update(state); remove('')
      if (result?.fileId === removal) setResult(undefined)
      if (state.files.active.length) show('history')
      else { reset(); engine.start() }
    })
  }
  function open(id: string) {
    void task('Opening an earlier result', async engine => {
      setResult(await engine.send<Result>('study', {id}))
      window.scrollTo(0, 0)
    })
  }
  function back() {
    if (busy) return
    setResult(undefined); error(''); offer(''); ask(''); window.scrollTo(0, 0)
  }
  const failed = status.phase === 'failed'
  const ready = status.phase === 'ready'
  const active = workspace.files.active

  // Keep the in-memory worker outside Activity. Deactivate the dialog and
  // figure effects on the other route without losing drafts or selections.
  return <Activity mode={visible?'visible':'hidden'}>
    <header className="pageHead">
      <div className="bar">
        <button className="brand" onClick={back} aria-label="ScholarLens home"><Lens />ScholarLens</button>
        <span className="edition">File explorer</span>
        <nav aria-label="Resources">
          <a href={backTo} aria-label="Recorded agent session"><ArrowRight className="backToSession" /><span>Agent session</span></a>
          {access && <button aria-label="Sign out of AI agents" onClick={lock}><LogOut/><span>Sign out</span></button>}
          {active.length > 0 && <button aria-label="History" onClick={() => show('history')}><Clock /><span className="historyText">History</span></button>}
          <button aria-label="Guide" onClick={() => show('guide')}><BookOpen /><span>Guide</span></button>
          <a href={home} target="_blank" rel="noreferrer" aria-label="GitHub repository"><Github /><span>GitHub</span></a>
        </nav>
      </div>
    </header>
    {(message || failed) && <div className="notice" role="alert">
      <CircleAlert /><span>{failed ? status.message : message}</span>
      {failed ? <button onClick={() => { reset(); worker.current?.start() }}><RotateCw /> Retry</button> :
        <>
          {retry && <button onClick={() => analyze({uploadId:retry, scope:'all'})}>Analyze whole file</button>}
          <button className="icon" onClick={() => { error(''); offer('') }} aria-label="Dismiss"><X /></button>
        </>}
    </div>}
    {result && worker.current ? <Analysis key={result.id} study={result} back={back} analyze={analyze}
        query={worker.current.query} requestAI={requestAI} exportFile={() => show('export')} /> :
      <Upload live={live} question={question} ask={ask} choose={choose} disabled={!!busy || failed}
        pending={pending} cancel={() => queue(undefined)} sample={sample} />}
    <footer className="pageFoot">
      <span role="status">{ready ? <CheckCircle2 /> : failed ? <CircleAlert /> : <LoaderCircle className="spin" />}
        {ready ? 'Browser analysis ready' : failed ? 'Engine unavailable' : status.message + '…'}</span>
      <button onClick={() => show('guide')}>File limits and privacy</button>
    </footer>
    {busy && <div role="status" className="busy"><span><LoaderCircle className="spin" />{busy}…</span></div>}
    {consent && visible && worker.current && <AgentDialog pending={consent} engine={worker.current}
      access={access} remember={remember} close={()=>review(undefined)} done={publish}
      local={job=>{review(undefined); void analyze(job)}}/>}
    {sheet && <Modal title="Choose a table" close={() => setSheet(undefined)}>
      <p className="hint">{sheet.file.name}</p>
      {sheet.sheets.map((name,i) => <button className="choice" key={i} onClick={() => choose(sheet.file, i)}>
        <Database /><span>{name}</span><ArrowRight /></button>)}
    </Modal>}
    {dialog === 'guide' && <Modal title="Using ScholarLens" close={() => show('')}><Guide /></Modal>}
    {dialog === 'history' && <Modal title="History" close={() => show('')}>
      <History workspace={workspace} open={open} discard={discard} clear={() => discard('')}
        retry={uploadId => (live ? requestAI : analyze)({uploadId, scope:'all'})} />
    </Modal>}
    {dialog === 'confirm' && <Modal title={removal ? 'Remove this file?' : 'Clear this workspace?'} close={() => show('history')}>
      <p className="hint">{removal ? active.find(f => f.id === removal)?.name + ' and its results' : 'All files and results'}
        {' '}will be removed from this tab. Your original files will stay on your device.</p>
      <div className="confirm"><button onClick={() => show('history')}>Cancel</button>
        <button className="danger secondary" onClick={confirm}>{removal ? 'Remove file' : 'Clear all'}</button></div>
    </Modal>}
    {dialog === 'export' && result && <Modal title="Export results" close={() => show('')}>
      <Exports save={kind => { download(result, kind); show('') }} />
    </Modal>}
  </Activity>
}

function App() {
  const [route, setRoute] = useState(location.hash)
  const [backTo, setBackTo] = useState('#v5-1')
  useEffect(() => {
    if (!route || /^#v5-(?:compare-)?\d+$/.test(route)) setBackTo(route || '#v5-1')
    else if (/^#(?:session|turn-\d+|compare-\d+)$/.test(route)) setBackTo('#session')
  }, [route])
  const [opened, setOpened] = useState(['#files','#live'].includes(location.hash))
  useEffect(() => {
    function routeChanged() {
      setRoute(location.hash)
      if (['#files','#live'].includes(location.hash)) setOpened(true)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', routeChanged)
    return () => window.removeEventListener('hashchange', routeChanged)
  }, [])
  const live = route === '#live'
  const files = route === '#files' || live
  const replay = fileRunFor(route)
  useEffect(() => {
    if (files) {
      document.documentElement.lang = 'en'
      document.title = live ? 'ScholarLens · AI file analysis' : 'ScholarLens · File explorer'
    }
  }, [files,live])
  return <>
    {!files && (replay ? <FileReplay key={replay} name={replay}/> : <Recorded route={route} home={home} />)}
    {opened && <FilesApp visible={files} live={live} backTo={backTo}/>}
  </>
}

createRoot(document.getElementById('root')!).render(<App />)
