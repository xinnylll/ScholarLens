import { useContext, useEffect, useRef, useState, type CSSProperties } from 'react'
import { ArrowLeft, ArrowUpRight, Check, RotateCw, Rows3 } from 'lucide-react'
import { LinkedRows } from '../src/LinkedRows'
import { Comparison, PaneSplit } from '../src/Review'
import { ReviewLanguage } from '../src/reviewLanguage'
import { sameRows } from '../src/metrics'
import { count } from '../src/types'
import type { Selection, Study } from '../src/types'
import './linkedComparison.css'

type Pair = {
  before:number; after:number; bridge:string
  load:(n:number,signal:AbortSignal)=>Promise<Study>
  frameURL:(file:string)=>string
  turnURL?:string
}

export function LinkedFigure({study, url, bridge, selection, select}:{
  study:Study; url:string; bridge:string; selection:Selection; select:(s:Selection)=>void
}) {
  const zh=useContext(ReviewLanguage)==='zh'
  const frame=useRef<HTMLIFrameElement>(null)
  const [loaded, setLoaded]=useState(false)
  const [draw, updated]=useState(0)
  const [status, setStatus]=useState<'loading'|'ready'|'failed'>('loading')
  const current=useRef(selection)
  current.current=selection
  function paint() {
    frame.current?.contentWindow?.postMessage({kind:'highlight',payload:current.current},'*')
  }
  useEffect(()=>{
    if (!loaded) return
    const stop=new AbortController()
    const timer=setTimeout(()=>setStatus('failed'),45000)
    function receive(e:MessageEvent) {
      if (e.source!==frame.current?.contentWindow || e.origin!=='null' || e.data?.type!=='linked-record') return
      const {kind,payload}=e.data
      if (kind==='ready') {clearTimeout(timer);setStatus('ready'); updated(n=>n+1); paint()}
      if (kind==='error') {clearTimeout(timer);setStatus('failed')}
      if (kind!=='selection' || !payload || typeof payload!=='object' || Array.isArray(payload)) return
      if (Object.entries(payload).every(([k,indices])=>Object.hasOwn(study.tables,k) &&
        Array.isArray(indices) && indices.length<=3000 && indices.every(i=>Number.isSafeInteger(i) &&
          i>=0 && i<study.tables[k].length))) select(payload)
    }
    window.addEventListener('message',receive)
    fetch(url,{signal:stop.signal,credentials:'omit',redirect:'error'})
      .then(r=>{ if (!r.ok) throw Error(); return r.arrayBuffer() })
      .then(payload=>{
        if (!stop.signal.aborted) frame.current?.contentWindow?.postMessage({kind:'attach',payload},'*',[payload])
      })
      .catch(()=>{ if (!stop.signal.aborted) setStatus('failed') })
    return ()=>{stop.abort(); clearTimeout(timer); window.removeEventListener('message',receive)}
  },[url,loaded,select,study])
  useEffect(()=>{if(status==='ready') paint()},[status,selection])
  return <div className="linkedSurface" data-draw={draw}>
    {status!=='failed' && <iframe ref={frame} sandbox="allow-scripts" title={study.title}
      referrerPolicy="no-referrer" src={'./browser/linked.html?v='+bridge} onLoad={()=>setLoaded(true)}/>}
    {status==='loading' && <span role="status">{zh?'正在验证图形…':'Verifying figure…'}</span>}
    {status==='failed' && <p role="alert">{zh?'图形未通过校验或无法运行。':'Figure unavailable or integrity check failed.'}</p>}
  </div>
}

export function LinkedComparison({before,after,bridge,load,frameURL,turnURL='#turn-'}:Pair) {
  const zh=useContext(ReviewLanguage)==='zh'
  const [studies, setStudies]=useState<Study[]>()
  const [failed, setFailed]=useState(false)
  const [selection, select]=useState<Selection>({})
  const [generation, restart]=useState(0)
  const [balance, setBalance]=useState(50)
  useEffect(()=>{
    const c=new AbortController()
    Promise.all([load(before,c.signal),load(after,c.signal)]).then(([a,b])=>{
      if (c.signal.aborted) return
      if (a.id!==b.parent || !sameRows(a,b)) throw Error()
      setStudies([a,b])
    }).catch(()=>{if (!c.signal.aborted) setFailed(true)})
    return ()=>c.abort()
  },[before,after,load])
  if (failed) return <p role="alert" className="recordWait">
    {zh?'记录校验失败，无法联动。':'These records could not be verified.'}
    <a href={turnURL+after}>{zh?'返回':'Back'}</a>
  </p>
  if (!studies) return <p role="status" className="recordWait">{zh?'核对数据行…':'Checking source rows…'}</p>
  const [a,b]=studies
  const positions=[before,after]
  const split={'--left-chart':balance+'fr','--right-chart':(100-balance)+'fr'} as CSSProperties
  return <section className="linkedPage">
    <div className="linkedHeading">
      <div>
        <a href={turnURL+after}><ArrowLeft/>{zh?'返回研究对话':'Back to conversation'}</a>
        <h1>{zh?'同一批数据，两种布局':'One dataset, two layouts'}</h1>
        <p><Check/>{zh?'已核对全部数据和行序。点选任一图形或表格行，两侧会同步标出。':
          'Every value and row position matches. Select a mark or a table row to locate it in both views.'}</p>
      </div>
      <div className="pairActions">
        <PaneSplit value={balance} change={setBalance} min={40}/>
        <button type="button" onClick={()=>document.querySelector('.linkedRows')?.scrollIntoView({block:'start'})}>
          <Rows3/>{zh?'查看数据':'Rows'} {count(selection)>0 && ' · '+count(selection)}</button>
        <button className="secondary" onClick={()=>{select({}); setBalance(50); restart(n=>n+1)}}><RotateCw/>{zh?'重置双图':'Reset both'}</button>
      </div>
    </div>
    <div className="linkedGrid" style={split}>
      {studies.map((study,i)=>
        <section className="linkedPlot" key={study.id}>
          <header>
            <span>{i===0?(zh?'原图':'Original'):(zh?'修订':'Revision')}</span>
            <h2 lang="zh">{study.design?.selected || study.title}</h2>
            <a href={turnURL+positions[i]} aria-label={(zh?'打开第 ':'Open turn ')+positions[i]}><ArrowUpRight/></a>
          </header>
          <LinkedFigure key={generation} study={study} selection={selection} select={select}
            url={frameURL('q'+positions[i]+'.embed.html')} bridge={bridge}/>
        </section>)}
    </div>
    <section className="revision">
      <h2>{zh?'实测差异':'Measured differences'}
        <span>{zh?'同尺寸下的原始测量。几何指标不能证明读者理解更快。':
          'Recorded at matching sizes. Geometry alone cannot establish reader performance.'}</span>
      </h2>
      <Comparison before={a} after={b} same={sameRows(a,b)} limit={5}/>
    </section>
    <LinkedRows tables={b.tables} selection={selection} select={select}/>
  </section>
}
