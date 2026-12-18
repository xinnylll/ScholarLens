import {useEffect, useRef, useState} from 'react'
import {Check, ChevronDown, Cloud, HardDrive, KeyRound, LoaderCircle, LockKeyhole,
  MousePointer2, ScanLine, ShieldCheck, X} from 'lucide-react'
import type {FileJob, Selection} from '../src/types'
import type {Engine, Published, Result} from './client'
import {Modal} from './Dialogs'
import {liveModel, previewOnly, runAgents, ServiceError, steps, unlock} from './live'
import type {Access, Pending} from './live'
import './agents.css'

export function Mode({live, disabled}:{live:boolean;disabled:boolean}) {
  return <div className="fileModes" role="group" aria-label="Analysis mode">
    <a aria-current={!live ? 'page':undefined} href={disabled ? undefined:'#files'}><HardDrive/> On device</a>
    <a aria-current={live ? 'page':undefined} href={disabled ? undefined:'#live'}><Cloud/> AI agents</a>
  </div>
}

type Props = {
  pending: Pending; engine:Engine; access?:Access; remember:(value?:Access)=>void
  close:()=>void; done:(value:Published)=>void; local:(job:FileJob)=>void
}

const suggestion = 'Choose a useful analysis of this table and explain your choice.'

export function AgentDialog({pending,engine,access,remember,close,done,local}:Props) {
  const {job, name} = pending
  const [aliases,mask] = useState(false)
  const profile = aliases ? {...pending.profile,fields:pending.profile.fields.map(f=>({...f,name:'F'+(f.index+1)}))} : pending.profile
  const [question,ask] = useState(job.question || suggestion)
  const [consent,approve] = useState(false)
  const [message,error] = useState('')
  const [index,step] = useState(-2)
  const controller = useRef<AbortController|null>(null)
  const code = useRef<HTMLInputElement>(null)
  const busy = index >= -1
  const hasSession = access && access.expires > Date.now()
  useEffect(()=>()=>controller.current?.abort(),[])
  function cancel() {
    if (index === 6) return
    controller.current?.abort()
    close()
  }
  async function submit() {
    const input = question.trim()
    if (previewOnly || !input || !consent || controller.current) return
    const abort = new AbortController()
    controller.current = abort
    error('')
    let active = hasSession ? access : undefined
    const password = code.current?.value || ''
    if (code.current) code.current.value = ''
    step(active ? 0 : -1)
    try {
      if (!active) {
        active = await unlock(password,abort.signal)
        abort.signal.throwIfAborted()
        remember(active)
      }
      const result = await runAgents(engine, {...pending,profile,job:{...job,question:input,aliases}},active,step,abort.signal)
      if (!abort.signal.aborted) done(result)
    } catch(e) {
      if (abort.signal.aborted) return
      if (e instanceof ServiceError && e.code === 'expired') remember(undefined)
      step(-2)
      error(e instanceof Error ? e.message : 'Unable to complete the analysis.')
    } finally {
      if (controller.current === abort) controller.current = null
    }
  }
  return <Modal title={busy ? 'Analyzing your table':previewOnly ? 'Preview field summary':'Review before sharing'} close={cancel}>
    <div className="agentDialog">
      <p className="fileScope"><ScanLine/><b>{name}</b> <span>{profile.size.toLocaleString('en-US')} {profile.scope === 'selected'?'selected ':''}rows</span></p>
      {busy ? <>
        <div role="status" aria-live="polite" className="stageName">
          {index === -1 ? 'Checking access…' : index === 6 ? 'Opening your figure…' : steps[index] + ' in progress…'}
        </div>
        <ol className="agentProgress">{steps.map((role,i)=>
          <li key={role} data-state={index === i?'active':index>i?'done':'next'}>
            <span>{index>i?<Check/>:index===i?<LoaderCircle className="spin"/>:i+1}</span>
            <div><b>{role}</b><small>{[
              'Choose an analysis for your question', 'Assign fields and a calculation',
              'Compute results from rows on this device', 'Choose encodings and a selection tool',
              'Test marks and interactions at three sizes', 'Check the method against your question'
            ][i]}</small></div>
          </li>)}</ol>
        <p className="hint">Stopping prevents later steps. A request already sent may still use credits.</p>
        <button className="secondary" disabled={index===6} onClick={cancel}><X/> Stop analysis</button>
      </> : <form onSubmit={e=>{e.preventDefault();void submit()}}>
        {message && <p className="agentError" role="alert">{message}</p>}
        <label className="aiField">Your question
          <textarea value={question} onChange={e=>{ask(e.target.value); approve(false)}}
            maxLength={600} rows={2} spellCheck={false} autoComplete="off" required />
        </label>
        {previewOnly ?
          <p className="hostNotice">Live access is private. This preview stays on your device. You can analyze the file locally below.</p> :
          <p className="shareText">ScholarLens sends your question and this profile to 168hours for <b>{liveModel}</b>.
            Review field names for sensitive details.</p>}
        <label className="consent aliases"><input type="checkbox" checked={aliases} onChange={e=>{
          mask(e.target.checked);approve(false)
        }}/>Replace field names with F1, F2, …</label>
        {aliases && <p className="aliasNote">Use aliases in the question too. Original names below are for your reference on this device.</p>}
        <div className="shareTable" tabIndex={0} aria-label="Shared field profile">
          <table><thead><tr><th>Field</th><th>Type</th><th>Valid</th><th>Distinct</th><th>Missing</th><th>Invalid</th></tr></thead>
            <tbody>{profile.fields.map(f=><tr key={f.index}><th scope="row">{f.name}{aliases && <small className="localName">{pending.profile.fields[f.index].name}</small>}</th><td className="kind">{f.kind} {f.unit}</td>
              <td data-label="Valid">{f.valid}</td><td data-label="Distinct">{f.distinct}</td>
              <td data-label="Missing">{f.missing}</td><td data-label="Invalid">{f.invalid}</td></tr>)}</tbody></table>
        </div>
        {!previewOnly && <p className="shareText">Agents also see method choices, field assignments, result counts and chart checks.
          Original files and row values stay in this tab. Anything you type above is shared.</p>}
        <details className="sharedData"><summary>Exact starting data <ChevronDown/></summary>
          <pre>{JSON.stringify({question:question.trim(),profile},null,2)}</pre></details>
        {!previewOnly && <>{!hasSession ? <label className="aiField access"><span><KeyRound/> Access code</span>
          <input ref={code} type="password" maxLength={128} required autoComplete="off" spellCheck={false}
            placeholder="Enter the code from your host"/></label> :
          <p className="verifiedAccess"><ShieldCheck/> Access verified for this tab</p>}
        <label className="consent"><input type="checkbox" required checked={consent} onChange={e=>approve(e.target.checked)}/>
          <span>I have permission to share these details and use the host’s model credits for this analysis.</span></label></>}
        <div className="agentActions">
          <button className={previewOnly?'primary':'secondary'} type="button" onClick={()=>local({...job,question:question === suggestion?'':question.trim()})}>
            <HardDrive/> Use on device</button>
          {!previewOnly && <button type="submit" className="primary" disabled={!question.trim() || !consent}>
            <LockKeyhole/> Run AI analysis</button>}
        </div>
      </form>}
    </div>
  </Modal>
}

export function AgentNotes({study, select, recorded=false}:{study:Result;select:(v:Selection)=>void;recorded?:boolean}) {
  if (!study.agents || !study.receipts) return null
  const {agents:a,spotlight:s} = study
  const action = s && (s.order === 'high'?'Highest':'Lowest') + ' ' +
    (s.count>1 ? s.count+' ' : '') + s.label.toLowerCase()
  const choices = [a.planner.reason,a.analyst.reason,a.visualization.reason,a.reviewer.reason]
  return <div className="agentNotes">
    {s && <button className="subtle quickPick" onClick={()=>select({[s.table]:s.indices})}>
      <MousePointer2/>{action}{s.indices.length > s.count ? ' · ties included':''}</button>}
    <details open={recorded || undefined}><summary><span><Cloud/>Agent activity</span><ChevronDown/></summary>
      <p><b>{study.model}</b> · {study.calls} calls · {study.tokens == null?'Token total unavailable':study.tokens.toLocaleString('en-US')+' tokens'}</p>
      <p>{study.question}</p>
      {study.receipts.map((r,i)=><div key={r.role} className="roleNote">
        <b>{r.role[0].toUpperCase()+r.role.slice(1)}</b><small>{(r.elapsed_ms/1000).toFixed(1)} s
          {r.tokens == null ? '' : ' · '+r.tokens.toLocaleString('en-US')+' tokens'}</small>
        <p>{choices[i]}</p>
        {i===0 && <p>{a.planner.alternative}</p>}
      </div>)}
      <p>The browser calculated the values. Agents reviewed field choices and checks without seeing the individual rows.</p>
    </details>
  </div>
}
