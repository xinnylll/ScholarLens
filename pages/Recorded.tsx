import { useContext, useEffect, useRef, useState } from 'react'
import {
  ArrowRight, ArrowUpRight, Braces, Check, ChevronRight, CircleAlert, Database,
  Download, Github, History, LayoutDashboard, Maximize2, MousePointer2, RotateCw,
} from 'lucide-react'
import { ReviewLanguage } from '../src/reviewLanguage'
import { Lens } from '../src/Lens'
import { previewOnly } from './live'
import type { Study, Design } from '../src/types'
import { LinkedComparison } from './LinkedComparison'
import { Verified, readRecord, type VerifiedIndex } from './Verified'
import { Comparison, EvidenceMetrics } from '../src/Review'
import { sameRows } from '../src/metrics'
import type { Viewport, Checks } from '../src/metrics'
import '../src/review.css'
import './recorded.css'

type AuditView = Viewport & {
  bindings: NonNullable<Viewport['bindings']>
  layout: {label_overlap:number; clipped:number}
  issues: string[]
}
type RecordDoc = Omit<Study, 'checks' | 'design'> & {design: Design; card?: {name:string}; candidates: {id:string; name:string}[]
  measurements: {op:string;seed?:number;method:string}[]; checks: Omit<Checks, 'views'> & {views:AuditView[]}}
type Attempt = {turn:number;attempt:number;status:string;calls:number;tokens:number;model:string
  revision:string;reason?:string;repairs:{stage:string;error:string}[]}
type Guide = {title:string;label:string;question:string;guide:string;reading:string;tip:string}
type RecordIndex = {
  current?: VerifiedIndex
  proof: Proof & {turn:number}
  pairs:Record<string,number>; bridge:string
  path:string; files:Record<string,string>; requests:number; reported_tokens:number
  unknown_usage:number; turns:number[]; attempts:Attempt[]
  notes:Guide[]; chinese:Guide[]; standalone:number[]
  inherited:{turn:number;release:string}; parent_attempts:Attempt[]; parent_receipts:string
}
type Selected = [string,number][]
declare const __RECORDING__: RecordIndex
const index = __RECORDING__
const root = './agent-runs/' + index.path + '/'
const url = (path:string) => root + path + '?v=' + index.files[path].slice(0,16)
const format = (n:number) => n.toLocaleString('en-US')
const inEnglish=(english:string,_chinese:string)=>english
const inChinese=(_english:string,chinese:string)=>chinese
const useCopy=()=>useContext(ReviewLanguage)==='zh'?inChinese:inEnglish
const tabs = [
  {label:'Figure', chinese:'图表', Icon:LayoutDashboard}, {label:'Data & SQL', chinese:'数据与 SQL', Icon:Database},
  {label:'Code', chinese:'代码', Icon:Braces}, {label:'Activity', chinese:'过程', Icon:History},
] as const

async function loadTurn(turn:number, signal:AbortSignal):Promise<RecordDoc> {
  const file = 'q' + turn + '.json'
  return readRecord(url(file),index.files[file],signal)
}

type Reading = {width:number;height:number;share:number;names:number;scroll:number;crossings:number;occlusions:number;labelEdges:number;ambiguity:number}
type Proof = {before:string;after:string;source:string;views:{before:Reading;after:Reading}[]}

function Reflow({proof}:{proof:Proof}) {
  const t=useCopy()
  const [selected,choose]=useState(0)
  const pair=proof.views[selected]
  const values=(v:Reading)=>[(100*v.share).toFixed(1)+'%',v.names,v.scroll+' px',v.crossings,v.occlusions,v.labelEdges,(100*v.ambiguity).toFixed(2)+'%']
  const a=values(pair.before), b=values(pair.after)
  const labels=[t('Component footprint','主连通块包围盒占比'),t('Visible names','图内姓名'),t('Horizontal scroll','横向溢出'),
    t('Crossing pairs','交叉边对'),t('Node–edge occlusions','节点与边遮挡'),t('Label–edge occlusions','标签与边遮挡'),t('Ambiguous length','歧义长度占比')]
  return <details className="reflow">
    <summary>{t('View the original and revised layouts','查看改图前后对照')}</summary>
    <p>{t('Both layouts use the same authors, coauthor pairs, papers, communities and betweenness scores. Open either original capture at full size.',
      '两个版本的作者、合著关系、论文清单、社群和中介中心性已按 ID 核对一致。点击任一截图可查看原图。')}</p>
    <div className="reflowImages">{[proof.before,proof.after].map((file,i)=>
      <figure key={file}>
        <figcaption>{i?t('Revised · v4','新版 · v4'):t('Original · v3','原版 · v3')}</figcaption>
        <a href={file} target="_blank" rel="noreferrer">
          <img src={file} loading="lazy" width="1100" height="700"
            alt={i?t('New layout with direct names and isolated items in a strip','新版布局，标出姓名并单列孤立点'):
              t('Original layout with a compact center','原版布局，主连通块集中于中心')}/>
        </a>
      </figure>
    )}</div>
    <div className="measureSize">
      <label>{t('Measured size','测量尺寸')} <select value={selected} onChange={e=>choose(Number(e.target.value))}>
        {proof.views.map(({after:v},i)=><option value={i} key={v.width}>{v.width} × {v.height}</option>)}
      </select></label>
      <a href={proof.source} download>{t('Measurements','下载测量记录')} <Download/></a>
    </div>
    <table><thead><tr><th>{t('Measurement','测量项')}</th><th>v3</th><th>v4</th></tr></thead>
      <tbody>{labels.map((label,i)=><tr key={label}><th scope="row">{label}</th><td>{a[i]}</td><td>{b[i]}</td></tr>)}</tbody>
    </table>
    <p>{t('Screenshots use 1,100 × 700. The table comes from separate browser measurements at the selected size. The footprint includes white space inside the bounding box. Geometry alone cannot establish reader performance.',
      '截图尺寸为 1,100 × 700。表格来自所选尺寸下单独进行的浏览器测量。包围盒包含内部空白，几何指标无法证明读者理解速度。')}</p>
  </details>
}

function Rows({doc, selected}:{doc:RecordDoc;selected:Selected}) {
  const t=useCopy()
  const [table, choose] = useState(selected[0]?.[0] ?? Object.keys(doc.tables)[0])
  const [page, move] = useState(0)
  const data=doc.tables[table]
  const keys=Object.keys(data[0])
  const highlighted = new Set(selected.filter(([k])=>k===table).map(([,i])=>i))
  const ids = highlighted.size ? Array.from(highlighted) : data.map((_,i)=>i)
  const slice = ids.slice(page*10,page*10+10)
  return <div className="recordBody">
    <h3>{t('Source tables','原始数据表')}</h3>
    <div className="tableControls">
      <select aria-label={t('Source table','原始数据表')} value={table} onChange={e=>{choose(e.target.value);move(0)}}>
        {Object.entries(doc.tables).map(([k,v])=><option key={k} value={k}>{k} ({v.length})</option>)}
      </select>
      <span>{highlighted.size ? t('Selected rows','已选行') : t('All rows','全部行')} · {page*10+1}–{page*10+slice.length}{t(' of ',' / ')}{ids.length}</span>
      {ids.length>10 && <><button disabled={!page} onClick={()=>move(page-1)}>{t('Previous','上一页')}</button>
        <button disabled={(page+1)*10>=ids.length} onClick={()=>move(page+1)}>{t('Next','下一页')}</button></>}
    </div>
    <div className="savedTable" tabIndex={0} role="region" aria-label={t('Recorded source rows','录制的原始数据行')}>
      <table><thead><tr><th>{t('Index','行号')}</th>{keys.map(k=><th key={k}>{k}</th>)}</tr></thead>
        <tbody>{slice.map(i=><tr key={i}><th scope="row">{i}</th>{keys.map(k=>{
          const value = String(data[i][k] ?? '—')
          return <td key={k}>{value.length>80 ?
            <details><summary>{t('View full value','展开完整内容')}</summary><div>{value}</div></details> : value}</td>
        })}</tr>)}</tbody>
      </table>
    </div>
    <h3>{doc.parent && !Object.keys(doc.queries).length ? t('Reused rows','复用数据') : t('Read-only SQL','只读 SQL')}</h3>
    {Object.entries(doc.queries).map(([k,v])=><details key={k} open>
      <summary>{k}</summary><pre>{v}</pre></details>)}
    {!Object.keys(doc.queries).length && <p>{t('The earlier result is reused in full. No new query ran.','完整复用上一问的结果，没有执行新查询。')}</p>}
    <p>{t('Table fingerprint','数据表指纹')} <code>{doc.fingerprint}</code></p>
    <h3>{t('Method recorded by the Analyst','分析智能体记录的方法')}</h3><p lang="zh">{doc.method}</p>
  </div>
}

function Activity({doc,turn}:{doc:RecordDoc;turn:number}) {
  const t=useCopy()
  const inherited=turn===index.inherited.turn
  const attempts = inherited ? index.parent_attempts : index.attempts.filter(a=>a.turn===turn)
  const receipts = inherited ? './agent-runs/'+index.inherited.release+'/receipts.json?v='+index.parent_receipts.slice(0,16)
    : url('receipts.json')
  return <div className="recordBody activityLog">
    <h3>{t('Planner · Design choice','规划智能体 · 设计选择')}</h3>
    <p lang="zh">{doc.design.rationale}</p>
    <ul>{doc.design.options.map(option=><li key={option.name} lang="zh">
      <b>{option.name}</b> {option.basis} {option.rejection || <span className="chosen"><Check/> {t('Selected','已选方案')}</span>}
    </li>)}</ul>
    <details><summary>{t('Retrieved techniques','检索到的技术')}</summary>
      <ol>{doc.candidates.map(c=><li key={c.id}>{c.name}</li>)}</ol>
    </details>
    <h3>{t('Analyst','分析智能体')} · {Object.keys(doc.queries).length ? t('Computation','计算') : t('Reuse','复用')}</h3>
    {doc.measurements.map(m=><p key={m.op}><code>{m.op}</code> {m.method}{m.seed!=null && t(' Seed ',' 随机种子 ')+m.seed}</p>)}
    {!Object.keys(doc.queries).length && <p>{t('The table fingerprint matches the previous turn.','数据表指纹与上一问一致。')}</p>}
    <h3>{t('Visualization · Generated program','可视化智能体 · 生成程序')}</h3>
    <p>{doc.card?.name ?? doc.design.selected} · {doc.design.marks.map(m=>m.table+' → '+m.tag).join(' · ')}</p>
    <p lang="zh">{doc.algorithm}</p>
    <h3>{t('Verifier · Browser checks','验证器 · 浏览器检查')}</h3>
    <div className="savedTable"><table>
      <thead><tr><th>{t('Viewport','视口')}</th><th>{t('Rows bound','绑定行数')}</th><th>{t('Clipped labels','裁切标签')}</th><th>{t('Overlap','标签重叠')}</th><th>{t('Flags','警告')}</th></tr></thead>
      <tbody>{doc.checks.views.map(v=><tr key={v.width}>
        <th scope="row">{v.width} × {v.height}</th>
        <td>{v.bindings.map(x=>x.covered+'/'+x.total).join(' · ')}</td>
        <td>{v.layout.clipped}</td><td>{v.layout.label_overlap}</td><td>{v.issues.length}</td></tr>)}</tbody>
    </table></div>
    <details><summary>{t('Inspect flags, metrics and encoding checks','查看警告、指标与编码反读')}</summary>
      <EvidenceMetrics checks={doc.checks}/>
    </details>
    <p>{t('These are geometric and interaction tests. No reader study was conducted.','这些指标来自几何测量和交互测试，尚未开展读者实验。')}</p>
    <h3>{t('Reviewer · Outcome','审查智能体 · 结果')}</h3><p lang="zh">{doc.caption}</p>
    <h3>{t('Attempts and repairs','尝试与修复')}</h3>
    {inherited && <p>{t('This first turn and its selection come from the v3 recording. Its requests are counted in the original ledger.', '第一问与选区来自 v3 录制，调用计入原版台账。')}</p>}
    {attempts.map(a=><details key={a.attempt} open={a.status!=='rendered'||a.repairs.length>0}>
      <summary>{t('Attempt ','尝试 ')}{a.attempt} · {a.status==='rendered' ? t('rendered','已生成') : t('failed','失败')} · {a.calls} {t('requests','次请求')}</summary>
      {a.reason && <p>{a.reason}</p>}
      {a.repairs.map((r,i)=><p key={i}>{r.stage} · {r.error}</p>)}
      <p>{t('Source revision','代码版本')} <code>{a.revision.slice(0,10)}</code></p>
    </details>)}
    <details><summary>{t('All events in the accepted run','本次通过审查的完整事件')}</summary>
      <ol>{doc.history.map((e,i)=><li key={i}><b>{e.seconds}s · {e.role} · {e.action}</b><p>{e.detail}</p></li>)}</ol>
    </details>
    <p><a href={receipts} download="receipts.json">{t('Request receipts','请求台账')} <Download /></a>
    <a href={url('q'+turn+'.audit.json')} download>{t('Independent audit','独立核验')} <Download /></a></p>
  </div>
}

function Viewer({doc,turn,tip}:{doc:RecordDoc;turn:number;tip:string}) {
  const t=useCopy()
  const [tab, setTab] = useState(0)
  const [selected, select] = useState<Selected>([])
  const [broken, error] = useState(false)
  const [generation, restart] = useState(0)
  const frame = useRef<HTMLIFrameElement>(null)
  const stem = 'q' + turn
  useEffect(()=>{
    const receive=(e:MessageEvent)=>{
      if(e.source!==frame.current?.contentWindow||e.origin!=='null'||e.data?.type!=='recorded-view')return
      if(e.data.kind==='error')error(true)
      if(e.data.kind!=='selection'||!Array.isArray(e.data.rows)||e.data.rows.length>5)return
      const next:Selected=[]
      for(const row of e.data.rows) {
        if(!Array.isArray(row)||row.length!==2)return
        const [key,ids]=row
        if(typeof key!=='string'||!Object.hasOwn(doc.tables,key)||!Array.isArray(ids)||ids.length>doc.tables[key].length)return
        for(const i of ids) {
          if(!Number.isSafeInteger(i)||i<0||i>=doc.tables[key].length)return
          next.push([key,i])
        }
      }
      select(next)
    }
    window.addEventListener('message',receive)
    return ()=>window.removeEventListener('message',receive)
  },[doc])
  return <section className="recordViewer" aria-label={t('Recorded result','录制结果')}>
    <div className="viewBar">
      <div role="group" aria-label={t('Inspect result','查看结果')}>{tabs.map(({label,chinese,Icon},i)=>
        <button key={label} aria-pressed={tab===i} onClick={()=>setTab(i)}><Icon/>{t(label,chinese)}</button>)}</div>
      <div className="viewExports">
        <a href={url(stem+'.html')} target="_blank" rel="noreferrer"
          title={t('Open full-size figure','打开大图')} aria-label={t('Open full-size figure','打开大图')}><Maximize2/></a>
        <a href={url(stem+'.html')} download={'ScholarLens-'+stem+'.html'} title={t('Download offline figure','下载离线图表')}
          aria-label={t('Download offline figure','下载离线图表')}><Download/><span>{t('Offline HTML','离线 HTML')}</span></a>
      </div>
    </div>
    <div className="viewPort">
      <div className={'savedFigure'+(tab!==0?' isAway':'')} inert={tab!==0}>
        {broken ? <p role="alert">{t('Figure unavailable. Open the offline HTML to inspect this turn.','图表未能加载。可打开离线 HTML 查看本问。')}</p> :
          <iframe key={generation} sandbox="allow-scripts" referrerPolicy="no-referrer" src={url(stem+'.embed.html')}
            ref={frame} title={t('Recorded figure ','录制图表 ')+turn} />}
      </div>
      {tab===1 && <Rows doc={doc} selected={selected}/>}
      {tab===2 && <div className="recordBody"><h3>{t('JavaScript from the Visualization agent','可视化智能体生成的 JavaScript')}</h3>
        <p>{t('The host supplies verified tables, libraries and mark handlers to an isolated frame.','宿主向隔离环境提供已核验的数据表、图形库和交互接口。')}</p>
        <pre className="rendererText">{doc.code}</pre></div>}
      {tab===3 && <Activity doc={doc} turn={turn}/>}
    </div>
    <div className="selectionStrip" aria-live="polite">
      {selected.length ? <button onClick={()=>setTab(1)}><Database/>{selected.length}{t(' selected · View rows',' 项已选 · 查看原始行')}<ChevronRight/></button> :
        <span><MousePointer2/> {tip}</span>}
      <div className="recordActions">
        <button aria-label={t('Reset view','重置视图')} title={t('Reset view','重置视图')} onClick={()=>{
          select([]); error(false); setTab(0); restart(n=>n+1)
        }}><RotateCw/><span>{t('Reset view','重置视图')}</span></button>
        <a href={url(stem+'.json')} download title={t('Download full run','下载完整记录')}><Braces/> {t('Run JSON','记录 JSON')}</a>
      </div>
    </div>
  </section>
}


// The same comparison code serves both the local app and this static reader.
// Load the exact parent only on a reuse turn, including deep links to a revision.
function Revision({doc,turn}:{doc:RecordDoc;turn:number}) {
  const t=useCopy()
  const [prior, setPrior] = useState<RecordDoc>()
  const [failed, setFailed] = useState(false)
  useEffect(()=>{
    const cancel=new AbortController()
    loadTurn(turn-1,cancel.signal).then(previous=>{
      if(cancel.signal.aborted)return
      if(previous.id!==doc.parent || !sameRows(previous,doc))throw Error('Mismatched earlier turn')
      setPrior(previous)
    }).catch(()=>{if(!cancel.signal.aborted)setFailed(true)})
    return ()=>cancel.abort()
  },[turn,doc])
  if(failed)return <p role="alert">{t('Could not verify the original rows. Comparison unavailable.','原始数据核对失败，无法比较。')}</p>
  if(!prior)return <p role="status">{t('Checking the original rows…','正在核对原始数据…')}</p>
  return <section className="revision">
    <h2>{t('Layout comparison','布局对比')} <span>{t('Turn ','第 ')}{turn-1} → {turn}{t(' · Identical source rows',' 问 · 原始行完全相同')}</span></h2>
    <a className="compareJump" href={'#compare-'+turn}>{t('Inspect both interactive figures','联动查看两张交互图')} <ArrowRight/></a>
    <Comparison before={prior} after={doc} same={sameRows(prior,doc)}/>
  </section>
}

function Turn({turn,home}:{turn:number;home:string}) {
  const t=useCopy()
  const [doc, setDoc] = useState<RecordDoc>()
  const [failed, setFailed] = useState(false)
  const [retry, tryAgain] = useState(0)
  useEffect(()=>{
    const cancel = new AbortController()
    loadTurn(turn,cancel.signal).then(data=>{
      if(!cancel.signal.aborted)setDoc(data)
    }).catch(()=>{if(!cancel.signal.aborted)setFailed(true)})
    return ()=>cancel.abort()
  },[turn,retry])
  if(failed)return <div className="recordWait" role="alert"><CircleAlert/> {t('The recorded result could not be verified.','录制文件未能通过校验。')}
    <button className="secondary" onClick={()=>{setFailed(false);tryAgain(retry+1)}}><RotateCw/> {t('Try again','重试')}</button></div>
  if(!doc)return <div className="recordWait" role="status">{t('Opening the recording…','正在打开录制记录…')}</div>
  const next = turn<index.turns.length
  const revision = index.pairs[turn] ? turn : index.turns.find(n=>index.pairs[n]===turn)
  const directions = t===inEnglish ? index.notes : index.chinese
  const note = directions[turn-1]
  const repairs=doc.trace?.filter(x=>x.node==='Repair').length ?? 0
  return <>
    <div className="recordIntro">
      <div><div className="recordMeta"><span>{index.standalone.includes(turn) ? t('Independent run','独立提问') : t('Recorded session','真实运行回放')}</span><b>{doc.model}</b> · TVCG 2019–2024</div>
        <h1>{directions[turn-1].title}</h1></div>
      {revision && <a className="secondary openComparison" href={'#compare-'+revision}>
        <LayoutDashboard/>{t('Compare layouts','并排比较布局')}</a>}
      <div className="turnChange">
        {next ? <a href={'#turn-'+(turn+1)} className="primary">
          {index.standalone.includes(turn+1) ? t('Explore a new question','查看独立提问') :
            turn===1 ? t('See the follow-up','查看追问') : t('See the revision','查看改图')}<ArrowRight/></a> :
          <a href={home+'#run-it-locally'} rel="noreferrer" target="_blank" className="secondary">{t('Run locally','在本机运行')}<ArrowUpRight/></a>}
      </div>
    </div>
    <div className="recordGrid">
      <aside className="conversation">
        <h2>{t('Conversation','研究对话')}</h2>
        <ol>{index.turns.map(n=><li key={n} className={index.standalone.includes(n)?"independent":undefined}>
          <a className="turnLink" href={'#turn-'+n} aria-current={turn===n?'step':undefined}>
            <span className="turnNumber">{index.standalone.includes(n)?'+' : String(n).padStart(2,'0')}</span>
            <span><b>{directions[n-1].label}</b><span className="turnText">{directions[n-1].question}</span></span>
          </a>
        </li>)}</ol>
        <p className="phoneQuestion">{directions[turn-1].question}</p>
        <details className="originalQ">
          <summary>{t('Original question','问题全文')}</summary><p lang="zh">{doc.question}</p>
        </details>
        <p className="playbackNote">{
          index.standalone.includes(turn)
            ? t('This question starts from the article snapshot with no prior selections or results.','这一问从原始论文数据开始，没有沿用之前的选区或结果。')
            : t('Each turn uses its recorded selection. Ask new questions in the local app.','回放沿用录制时的选区。要提出新问题，请运行本地应用。')
        }</p>
        <p className="smallStat">{
          index.inherited.turn===turn ? t('Original run','沿用原版') : t('Accepted run','通过审查')
        } · {doc.calls} {t('model calls','次调用')} · {repairs} {t(repairs===1?'repair':'repairs','次修复')}</p>
      </aside>
      <div className="figureColumn">
        <Viewer doc={doc} turn={turn} tip={note.tip}/>
        <div className="recFinding">
          <p className="guide"><MousePointer2/>{note.guide}</p>
          <div className="checked"><span><Check/> {t('Independently checked','已独立核验')}</span>
            <a href={url('q'+turn+'.audit.json')} download>{t('Audit JSON','核验 JSON')}<Download/></a></div>
          <p className="reading">{note.reading}</p>
          {t===inEnglish && <p className="languageNote">The interactive programs and original model output are preserved in Chinese.</p>}
          <details><summary>{t('Original reviewer caption','审查智能体原始说明')}</summary><p lang="zh">{doc.caption}</p></details>
        </div>
        {turn===index.proof.turn && <Reflow proof={index.proof}/>}
        {doc.parent && !Object.keys(doc.queries).length && <Revision doc={doc} turn={turn}/>}
      </div>
    </div>
  </>
}

export function Recorded({route,home}:{route:string;home:string}) {
  const revision=Number(/^#compare-([0-9]+)$/.exec(route)?.[1])
  const before=index.pairs[revision]
  const current=(!route || route.startsWith('#v5-')) ? index.current : undefined
  const comparing=!!before || !!current?.turns.some(t=>t.pair && route==='#v5-compare-'+t.turn)
  const tally=current || index
  const number=Number(/^#turn-([0-9]+)$/.exec(route)?.[1])
  const turn = index.turns.includes(number) ? number : 1
  const [english,setEnglish] = useState(()=>new URL(location.href).searchParams.get('lang')==='en')
  const language=english?'en':'zh'
  const t=english?inEnglish:inChinese
  function toggle() {
    const next=new URL(location.href)
    if(english)next.searchParams.delete('lang')
    else next.searchParams.set('lang','en')
    history.replaceState(history.state,'',next)
    setEnglish(!english)
  }
  useEffect(()=>{
    document.documentElement.lang=english?'en':'zh-CN'
    document.title='ScholarLens · '+(comparing?t('Compare layouts','并排比较布局'):t('Recorded agent session','多智能体分析回放'))
    return ()=>{document.documentElement.lang='en'}
  },[english,t,comparing])
  return <ReviewLanguage.Provider value={language}>
    <header className="pageHead sessionHead"><div className="bar">
      <a className="brand" href={index.current?'#v5-1':'#session'}><Lens/>ScholarLens</a>
      <span className="edition">{t('Multi-agent research','多智能体研究工作台')}</span>
      <nav aria-label={t('Workspaces','切换工作区')}>
        <button className="sessionLanguage" onClick={toggle} lang={english?'zh':'en'}>
          {t('中文','English')}
        </button>
        <a href={home} aria-label={t('GitHub repository','GitHub 仓库')} rel="noreferrer" target="_blank"><Github className="repoGlyph" aria-hidden/><span>GitHub</span></a>
        <a className="openFiles" href="#files">{t('Offline file demo','无 key 离线演示')}</a>
      </nav>
    </div></header>
    <main className="recordPage">
      {!current && index.current && <a className="currentLink" href="#v5-1">
        {t('Explore the latest session','查看最新一轮真实分析')} <ArrowRight/></a>}
      {current ? <Verified key={route} index={current} bridge={index.bridge} route={route} home={home}/> :
        before ? <LinkedComparison key={revision} before={before} after={revision} load={loadTurn}
        frameURL={url} bridge={index.bridge} /> : <Turn turn={turn} key={turn} home={home}/>}
      <footer className="recordFooter">
        <div><a href={home.replace('/tree/','/blob/')+(current?'/runs/'+current.edition+'/README.md':'/docs/revised-study.md')} target="_blank" rel="noreferrer">{t('Study notes','实验记录')} <ArrowUpRight/></a>
          <span>{t('New runs','本轮新增')} · {tally.requests} {t('requests including failed attempts','次请求，含失败尝试')} · {format(tally.reported_tokens)} {t('reported tokens','个已报告 token')}</span></div>
        <a href="#live">{previewOnly?t('File agent examples','查看多智能体文件分析示例'):t('Ask AI agents about a file','用多智能体分析自己的数据')} <ArrowRight/></a>
      </footer>
    </main>
  </ReviewLanguage.Provider>
}
