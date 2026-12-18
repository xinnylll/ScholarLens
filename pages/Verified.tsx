import {useCallback, useContext, useEffect, useState} from 'react'
import { ArrowRight, Braces, Check, Columns2, Download, FileSearch, MousePointerClick, RotateCw, Table2 } from 'lucide-react'
import { ReviewLanguage } from '../src/reviewLanguage'
import type { Selection, Study } from '../src/types'
import { count } from '../src/types'
import { EvidenceMetrics } from '../src/Review'
import { GateReport } from '../src/GateReport'
import { LinkedRows } from '../src/LinkedRows'
import { LinkedComparison, LinkedFigure } from './LinkedComparison'
import './verified.css'

export type VerifiedIndex = {
  edition:string; requests:number; reported_tokens:number; attempts:number
  files:Record<string,string>
  turns:{turn:number;id:string;question:string;title:string;pair:number|null;attempt:number;model:string;usedSelection:Selection}[]
}

export async function readRecord(url:string, expected:string, signal:AbortSignal) {
  const response=await fetch(url,{signal,credentials:'omit',redirect:'error'})
  if(!response.ok) throw Error('Recording unavailable')
  const raw=await response.arrayBuffer()
  const hash=await crypto.subtle.digest('SHA-256',raw)
  if (Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('')!==expected)
    throw Error('Mismatched recording')
  return JSON.parse(new TextDecoder().decode(raw))
}

function Inspection({doc}:{doc:Study}) {
  const zh=useContext(ReviewLanguage)==='zh'
  const parts = [
    [zh?'分析范围':'Scope',doc.scope],
    [zh?'设计选择':'Design choice',doc.design?.rationale],
    [zh?'计算方法':'Computation',doc.method],
    [zh?'绘图算法':'Rendering method',doc.algorithm]
  ]
  return <div className="inspection">
    {parts.map(([k,v])=><section key={k}><h3>{k}</h3><p>{v}</p></section>)}
    {!!doc.design?.options?.length && <details>
      <summary>{zh?'设计候选与取舍':'Alternatives and trade-offs'}</summary>
      <ol>{doc.design.options.map((o,i)=><li key={i}>
        <strong>{o.name}</strong><p>{o.basis}</p>{o.rejection && <p>{o.rejection}</p>}
      </li>)}</ol>
    </details>}
    <GateReport gate={doc.gate} checks={doc.checks} contract={doc.contract}/>
    <EvidenceMetrics checks={doc.checks}/>
    <details>
      <summary>{zh?'查看阶段与修复记录':'Stages and repairs'}</summary>
      <ol>{doc.history.map((e,i)=><li key={i}>
        <strong>{e.role} · {e.action}</strong> <small>{e.seconds} s</small>
        <p>{e.detail}</p>
      </li>)}</ol>
    </details>
    <details>
      <summary><Braces /> {zh?'检查 SQL 与 JavaScript':'Inspect SQL and JavaScript'}</summary>
      {Object.entries(doc.queries).map(([n,q])=><pre key={n}>{n}{'\n'}{q}</pre>)}
      {!!doc.operators?.length && <pre>{JSON.stringify(doc.operators,null,2)}</pre>}
      {Object.entries(doc.enrichments || {}).map(([n,q])=><pre key={n}>{n}{'\n'}{q}</pre>)}
      <pre>{doc.code}</pre>
    </details>
  </div>
}

type Props={index:VerifiedIndex;bridge:string;route:string;home:string}
export function Verified({index,bridge,route,home}:Props) {
  const zh=useContext(ReviewLanguage)==='zh'
  const tr=(cn:string,en:string)=>zh?cn:en
  const [doc, setDoc]=useState<Study>()
  const [failed, fail]=useState(false)
  const [pick, select]=useState<Selection>({})
  const [revision,reset]=useState(0)
  const [panel,open]=useState<'inspect'|'rows'|null>(null)
  const routeId=/^#v5-(compare-)?(\d+)$/.exec(route)
  const active=index.turns.find(v=>v.turn===Number(routeId?.[2]))||index.turns[0]
  const compare=!!(routeId?.[1] && active.pair)
  const paired=active.pair ? active : index.turns.find(t=>t.pair===active.turn)
  // The sandbox accepts a sealed program once. A language change must not
  // restart the attachment timeout for an already verified comparison.
  const file=useCallback((path:string)=>
    './verified/'+index.edition+'/'+path+'?v='+index.files[path].slice(0,16),[index])
  const load=useCallback(async (n:number, signal:AbortSignal):Promise<Study> => {
    const path='q'+n+'.json'
    const item=await readRecord(file(path),index.files[path],signal)
    if(item.id!==index.turns.find(x=>x.turn===n)?.id) throw Error('Unexpected recording')
    return item
  },[file,index])
  useEffect(()=>{
    if (compare) return
    const c=new AbortController()
    load(active.turn,c.signal).then(d=>{if(!c.signal.aborted)setDoc(d)})
      .catch(()=>{if(!c.signal.aborted)fail(true)})
    return ()=>c.abort()
  },[active.turn,compare,load])
  if (compare && active.pair) return <LinkedComparison before={active.pair} after={active.turn}
    bridge={bridge} load={load} frameURL={file} turnURL="#v5-"/>
  const stem='q'+active.turn
  const next=index.turns.find(t=>t.turn===active.turn+1)
  const original=next?.usedSelection
  const evidence=home+'/runs/'+index.edition
  function toggle(value:'inspect'|'rows') {
    open(v=>v===value?null:value)
  }
  return <article className="verifiedSession">
    <aside>
      <span className="editionTag">{index.edition.split('-')[0]} · {active.model}</span>
      <h1>{tr('研究对话','Research conversation')}</h1>
      <p>{tr('真实运行回放。可以点选和筛选，后续回答保留当时的选择。','Recorded live runs. Explore the figures freely. Follow-ups retain their original selections. The questions and charts are in Chinese.')}</p>
      <ol>{index.turns.map(n=><li key={n.turn}>
        <a href={'#v5-'+n.turn} data-turn={tr('问','Turn')} aria-label={n.question} aria-current={n.turn===active.turn?'step':undefined}>
          <span>{String(n.turn).padStart(2,'0')}</span><span lang="zh">{n.question}</span>
        </a></li>)}</ol>
      <p className="verifyQuestion" lang="zh">{active.question}</p>
      <div className="verifiedLinks">
        <a href="#session">{tr('查看上一版与独立提问','Previous release and a holdout')}</a>
        <a href={home+'#quickstart'} target="_blank" rel="noreferrer">{tr('本地运行并自由提问','Ask a new question locally')} <ArrowRight/></a>
      </div>
    </aside>
    {failed?<p role="alert">{tr('无法验证记录。','This record failed verification.')}</p>
      :!doc?<p role="status">{tr('正在核对记录…','Verifying the record…')}</p>
      :<div className="verifiedBody">
        <div className="verifiedTitle">
          <div><span><Check/> {doc.gate?.status==='soft_optimize'
              ? tr('已核验，含优化建议','Verified with suggestions') : tr('已核验','Verified')} · {doc.calls} {tr('次模型调用','model calls')} · {doc.checks.views?.[0]?.visible ?? tr('未记录','Not recorded')} {tr('个可见图元','visible marks')}</span>
            <h2 lang="zh">{doc.title}</h2></div>
          {paired && <a className="compareLatest" href={'#v5-compare-'+paired.turn}><Columns2 />{tr('并排对照','Compare layouts')}</a>}
        </div>
        <p className="verifiedCaption" lang="zh">{doc.caption}</p>
        <div className="verifiedPlot">
          <LinkedFigure key={revision} study={doc} selection={pick} select={select} url={file(stem+'.embed.html')} bridge={bridge}/>
          <nav aria-label={tr('图表工具','Figure tools')}>
            <button onClick={()=>{select({});reset(revision+1)}}><RotateCw/>{tr('重置','Reset')}</button>
            <button aria-pressed={panel==='rows'} onClick={()=>toggle('rows')}><Table2/>{tr('筛选数据','Filter rows')}{count(pick)?' ('+count(pick)+')':''}</button>
            <button aria-pressed={panel==='inspect'} onClick={()=>toggle('inspect')}><FileSearch/>{tr('检验过程','Inspect')}</button>
            {original && count(original)>0 && <button className="savedSelection" onClick={()=>{
              select({...original}); open('rows')
            }}>
              <MousePointerClick/>{tr('高亮下一问用到的 '+count(original)+' 行','Show '+count(original)+' rows used next')}
            </button>}
            <a href={file(stem+'.html')} download={'ScholarLens-v5-'+stem+'.html'}><Download/>{tr('离线图表','Offline figure')}</a>
          </nav>
        </div>
        {panel==='rows' && <LinkedRows tables={Object.fromEntries(Object.entries(doc.tables)
          .filter(([name])=>doc.checks.byTable?.[name]))} selection={pick} select={select}/>}
        {panel==='inspect' && <Inspection doc={doc}/>}
        <div className="recordSources">
          <a href={file(stem+'.json')} download>{tr('运行记录','Run JSON')}</a>
          <a href={file(stem+'.audit.json')} download>{tr('数据核对','Audit JSON')}</a>
          <a href={evidence} target="_blank" rel="noreferrer">{tr('所有尝试与回执','Attempts and receipts')}</a>
          {next && <a href={'#v5-'+next.turn}>{tr('下一问','Next turn')} <ArrowRight/></a>}
        </div>
      </div>}
  </article>
}
