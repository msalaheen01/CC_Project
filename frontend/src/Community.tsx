import { useEffect, useRef, useState } from 'react'
import { api } from './api'
import { label, msg } from './helpers'
import './community.css'

type IssueCase = {
  id:number; number:string; title:string; status:string; opened:string; location:string
  category:string; excluded:boolean; safety:boolean; overdue:number; review:boolean
}
type Pattern = {
  key:string; topic:string; context:string; kind:string; state:string; flags:string[]
  reasons:string[]; total:number; unresolved:number; locations:number; overdue:number
  reviews:number; recent:number; prior:number; older:number; duplicates:number; coordinate:boolean
  safety:number; unanswered:number; cases?:IssueCase[]
}
type Summary = {
  prior:string; start:string; end:string; current:string; groups:Pattern[]
  semantic:boolean; threshold:number; at:string; analysis:string
}
type Action = (key:string, action:string, id?:number)=>void
const names:Record<string,string> = {
  new:'New concentration', persistent:'Carried over', safety:'Safety concerns',
  agency:'Agency follow-up', increase:'Increasing', concentration:'Concentration',
}

function Brief({groups}:{groups:Pattern[]}) {
  const sections:[string,Pattern[]][] = [
    ['New concentrations',groups.filter(g=>g.flags.includes('new'))],
    ['Increasing volume',groups.filter(g=>g.flags.includes('increase'))],
    ['Persistent unresolved issues',groups.filter(g=>g.flags.includes('persistent'))],
    ['Overdue agency inquiries',groups.filter(g=>g.overdue || g.flags.includes('agency'))],
    ['Recurring health or safety concerns',groups.filter(g=>g.flags.includes('safety'))],
    ['Consider coordinated outreach',groups.filter(g=>g.coordinate)],
  ]
  return <section className="brief panel">
    <h2>Leadership overview</h2>
    <p>Patterns may appear in several sections. Review source records before coordinating a response.</p>
    <div>{sections.map(([name,items])=><section key={name}>
      <h3>{name}</h3>
      {!items.length && <small>None identified</small>}
      {items.map(g=><button key={g.key} onClick={()=>document.getElementById(g.key)?.focus()}>
        {g.context} / {g.topic}
        <span>{g.prior} to {g.recent} opened{g.older ? ' / '+g.older+' older unresolved' : ''}{g.overdue?' / '+g.overdue+' overdue follow-ups':''}</span>
      </button>)}
    </section>)}</div>
  </section>
}

function PatternCard({group:g,act,busy,close}:{
  group:Pattern; act:Action; busy:boolean; close:()=>void
}) {
  return <article className="panel pattern" id={g.key} tabIndex={-1}>
    <div className="pattern-line">
      <div><small>{g.kind} / {g.context}</small><h2>{g.topic}</h2></div>
      <div className="pattern-tags">
        {g.state!=='new' && <strong>{label(g.state)}</strong>}
        {g.flags.map(f=><span key={f} data-flag={f}>{names[f]}</span>)}
      </div>
    </div>
    <div className="pattern-metrics">
      {Object.entries({'Related cases':g.total,'Unresolved':g.unresolved,'Issue locations':g.locations,
        'Follow-ups overdue':g.overdue,'Reviews due':g.reviews}).map(([name,n])=>
        <div key={name}><b>{n}</b>{name}</div>)}
    </div>
    <p><strong>Cases opened</strong> / {g.prior} previous month / {g.recent} selected month / {g.older} earlier</p>
    {g.reasons.map(r=><div key={r}>{r}</div>)}
    {!!g.unanswered && <small>{g.unanswered} cases with outreach awaiting a recorded reply past the response deadline.</small>}
    {!!g.duplicates && <p>Possible duplicate records ({g.duplicates}) count once for alert thresholds.</p>}
    {!g.flags.length && <p>Below threshold after your exclusions.</p>}
    <div className="pattern-actions">
      <button disabled={busy} onClick={()=>g.cases ? close() : act(g.key,'inspect')}>
        {g.cases?'Close records':'Inspect cases'}
      </button>
      {g.cases && <label>My assessment
        <select disabled={busy} value={g.state} onChange={e=>act(g.key,e.target.value)}>
          <option value="new">Unassessed</option>
          <option value="acknowledged">Acknowledged</option>
          <option value="investigating">Investigating</option>
          <option value="dismissed">Dismissed</option>
        </select>
      </label>}
    </div>
    {g.cases && <>
      <small>Personal assessment only. Changes here leave cases and CARE clocks untouched.</small>
      {g.cases.map(r=><div className="source" key={r.id}>
        <div><a href={'#cases/'+r.id}>{r.number} / {r.title}</a>
          <div>{r.opened} / {r.category} / {label(r.status)} {r.location && ' / '+r.location}</div>
          <small>{[r.excluded && 'Excluded',r.safety && 'Safety concern recorded',
            r.review && 'Review due',r.overdue>0 && 'Agency follow-up overdue'].filter(Boolean).join(' / ')}</small>
        </div>
        <button disabled={busy} onClick={()=>act(g.key,r.excluded?'restore':'exclude',r.id)}>
          {r.excluded?'Restore match':'Exclude match'}
        </button>
      </div>)}
    </>}
  </article>
}

function calendarMonths() {
  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone:'America/New_York', year:'numeric', month:'2-digit',
  }).formatToParts(new Date())
  const year = Number(parts.find(p=>p.type==='year')?.value)
  const month = Number(parts.find(p=>p.type==='month')?.value)
  const key = (offset:number) => new Date(Date.UTC(year,month-1+offset,1)).toISOString().slice(0,7)
  return {previous:key(-1), current:key(0)}
}

export default function Community() {
  const {previous,current} = calendarMonths()
  const [month,select] = useState(previous)
  const [data,set] = useState<Summary>()
  const [error,warn] = useState('')
  const [busy,wait] = useState(false)
  const [hidden,reveal] = useState(false)
  const pending = useRef<AbortController | null>(null)
  useEffect(()=>{
    function visibility() {
      if (document.hidden) {
        pending.current?.abort()
        set(undefined)
        wait(false)
      }
    }
    document.addEventListener('visibilitychange', visibility)
    return ()=>{
      pending.current?.abort()
      document.removeEventListener('visibilitychange', visibility)
    }
  },[])
  function change(value:string) {
    set(undefined)
    warn('')
    reveal(false)
    select(value)
  }
  async function run(group?:string,action?:string,id?:number) {
    if(busy || (group && !data)) return
    const ctrl = new AbortController()
    pending.current = ctrl
    if (!group) change(month)
    wait(true)
    warn('')
    try {
      const body = group ? {month,group,action,case:id,analysis:data?.analysis} : {month}
      const result=await api<Summary>('community/',body,'POST',ctrl.signal)
      if(ctrl.signal.aborted) return
      set(result)
      if(group && (action==='dismissed' || !result.groups.find(g=>g.key===group)?.flags.length)) reveal(true)
    } catch(e) {
      if(ctrl.signal.aborted) return
      set(undefined)
      warn(msg(e))
    } finally { if(!ctrl.signal.aborted) wait(false) }
  }
  const groups=data?.groups??[]
  const active=groups.filter(g=>g.state!=='dismissed' && g.flags.length)
  const muted=groups.length-active.length
  return <div className="community">
    <h1>Community Issues</h1>
    <p>Choose a month to generate an internal Monthly Community Brief. Potential patterns require human review.</p>
    <form className="pattern-actions" onSubmit={e=>{e.preventDefault(); void run()}}>
      <label>Reporting month<input type="month" required disabled={busy} min="2000-01" max={current}
        value={month} onChange={e=>change(e.target.value)}/></label>
      <button type="button" disabled={busy} onClick={()=>change(previous)}>Previous month</button>
      <button type="button" disabled={busy} onClick={()=>change(current)}>Current month</button>
      <button type="submit" className="primary" disabled={busy}>Analyze Community Issues</button>
    </form>
    {error && <p role="alert">{error} Run the analysis again to reload your accessible cases.</p>}
    {!data && !busy && !error && <p>Analysis runs only when requested. Run it again for updated results.</p>}
    {busy && <p role="status">{data?'Checking case access...':'Analyzing visible cases locally...'}</p>}
    {data && <>
      <div className="period">
        <strong>Monthly Community Brief / {data.start} through {data.end}</strong>
        <div>Compared with {data.prior.slice(0,7)} / New York calendar months</div>
        <div>Analyzed {new Date(data.at).toLocaleString('en-US',{timeZone:'America/New_York',
          dateStyle:'medium',timeStyle:'long'})}</div>
        {data.current===data.start.slice(0,7) && <strong>Partial month compared with a full month.</strong>}
        <p>Only unresolved cases at cutoff are grouped. Older cases contribute to carryover, outside both monthly opening counts.
          Records may overlap people, households or incidents. Similar reports cannot confirm a cause or hazard.</p>
        {data.semantic ? <small>Local MiniLM / Every pair scores at least {data.threshold.toFixed(2)}.
          Each heading uses a sample case title. Check the shared context below.</small> :
          <strong role="alert">Local similarity unavailable. Broader category matches may include unrelated issues.</strong>}
        <div><small>Internal only. Status and deadlines use the cutoff. Text, recorded context and safety indicators reflect current records.</small></div>
      </div>
      <Brief groups={active}/>
      <div className="pattern-line">
        <h2>Potential patterns ({active.length})</h2>
        {!!muted && <button disabled={busy} onClick={()=>reveal(!hidden)}>
          {hidden?'Hide':'Show'} dismissed or below threshold ({muted})
        </button>}
      </div>
      {!active.length && <p>No active patterns met the thresholds in your accessible cases.</p>}
      {(hidden?groups:active).map(g=><PatternCard key={g.key} group={g} act={run} busy={busy}
        close={()=>set({...data,groups:groups.map(item=>({...item,cases:undefined}))})}/>)}
    </>}
  </div>
}
