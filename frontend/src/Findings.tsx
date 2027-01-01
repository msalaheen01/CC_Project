import { useEffect, useState } from 'react'
import { api } from './api'
import { label, msg } from './helpers'

type Search = Record<string,string>
type Stats = { groups: Record<string,[string,number][]>; definitions: string }
type Entry = { id:number; question:string; created:string; status:string }
type Directory = { reports:Entry[]; staff:Search }
type Report = Entry & Stats & {
  revision:number; editable:boolean; reviewed:string|null; changed:boolean
  filters:Search; method:string; reviewer:string; notes:string; excluded:number[]; added:number[]
  counts:Record<string,number>
  rows:{id:number;number:string;title:string;location:string;status:string;description:string}[]
}

export function Breakdown({stats}:{stats:Stats}) {
  return <>
    <div className="breakdowns">
      {Object.entries(stats.groups).map(([name,items])=><section key={name}>
        <h3>{name}</h3>
        {!items.length && <small>No cases</small>}
        {items.map(([key,count],index)=><div key={index}><span>{key}</span><strong>{count}</strong></div>)}
      </section>)}
    </div>
    <details><summary>Definitions and limitations</summary><p>{stats.definitions}</p></details>
  </>
}

export function Findings({search,token,counters}:{search:Search;token:string;counters:Search}) {
  const [directory,list] = useState<Directory>()
  const [report,show] = useState<Report>()
  const [reviewer,assign] = useState('0')
  const [notes,write] = useState('')
  const [excluded,exclude] = useState<number[]>([])
  const [number,enter] = useState('')
  const [error,warn] = useState('')
  const [busy,wait] = useState(false)
  useEffect(()=>{
    const ctrl = new AbortController()
    api<Directory>('findings/',undefined,'GET',ctrl.signal)
      .then(d=>{if(!ctrl.signal.aborted) list(d)})
      .catch(e=>{if(!ctrl.signal.aborted) warn(msg(e))})
    return ()=>ctrl.abort()
  },[report?.revision,report?.id])

  async function load(path:string,body?:unknown) {
    wait(true)
    warn('')
    try {
      const r = await api<Report>(path,body)
      show(r)
      write(r.notes)
      exclude(r.excluded)
      enter('')
    } catch(e) {
      const message = msg(e)
      if (message.includes('unavailable.') || message.includes('permission')) show(undefined)
      warn(message)
    }
    finally { wait(false) }
  }
  async function download(id:number) {
    try {
      const data = await api('findings/'+id+'/export/')
      const a = document.createElement('a')
      a.href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
      a.download = 'review-'+id+'.json'
      a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),1000)
    } catch(e) { show(undefined); warn(msg(e)) }
  }
  function save(finish=false) {
    if(report) void load('findings/'+report.id+'/',{revision:report.revision,notes,excluded,number,finish})
  }
  return <section className="panel finding">
    <h2>Staff fact-finding</h2>
    {error && <p role="alert">{error}</p>}
    {!report ? <>
      <div className="discovery-tools">
        <label>Reviewer<select value={reviewer} onChange={e=>assign(e.target.value)}>
          <option value="0">Myself</option>
          {Object.entries(directory?.staff??{}).map(([id,name])=><option key={id} value={id}>{name}</option>)}
        </select></label>
        <button disabled={busy} onClick={()=>load('findings/',{filters:search,token,reviewer})}>Start review</button>
        {directory?.reports.length ? <label>Saved reviews<select value="" disabled={busy}
          onChange={e=>load('findings/'+e.target.value+'/')}>
          <option disabled value="">Open a report</option>
          {directory.reports.map(r=><option key={r.id} value={r.id}>#{r.id} / {r.status} / {r.question || new Date(r.created).toLocaleString()}</option>)}
        </select></label>:null}
      </div>
      <small>The reviewer needs access to every match. Assigning a colleague sends an internal notice when you have a staff profile.</small>
    </> : <>
      <div className="discovery-heading">
        <h3>#{report.id} / {report.status} / {report.reviewer}</h3>
        <button disabled={busy} onClick={()=>{show(undefined);warn('')}}>Close report</button>
      </div>
      <strong>{report.question || report.filters.query || 'Structured search'}</strong>
      <p>{label(report.method)} / Created {new Date(report.created).toLocaleString()}
        {report.reviewed && ' / Reviewed '+new Date(report.reviewed).toLocaleString()}</p>
      <div className="discovery-line">{Object.entries(report.filters).map(([k,v])=>
        <span key={k} className="discovery-hit">{label(k)} = {v}</span>)}</div>
      {report.changed && <p role="alert">Case details or due indicators changed. {report.reviewed ?
        'Reviewed statistics remain frozen. Records below are current.' : 'Inspect the records and save a draft before completing review.'}</p>}
      <h3>{report.reviewed?'Reviewed snapshot':'Saved selection'} / {report.counts.total} {report.counts.total===1?'case':'cases'}</h3>
      <div className="discovery-line">{Object.entries(report.counts).map(([k,v])=>
        <strong key={k}>{counters[k]} {v}</strong>)}</div>
      <Breakdown stats={report}/>
      {report.reviewed && <button onClick={()=>download(report.id)}>Download aggregate JSON</button>}
      <h3>Candidate records</h3>
      <small>{report.rows.length-excluded.length} included / {excluded.length} excluded / {report.added.length} manually added</small>
      {report.rows.map(r=><article key={r.id}>
        <label><input type="checkbox" disabled={!report.editable || busy} checked={!excluded.includes(r.id)}
          onChange={e=>exclude(e.target.checked?excluded.filter(id=>id!==r.id):[...excluded,r.id])}/>
          {excluded.includes(r.id)?'Excluded':'Included'} {report.added.includes(r.id)?' / Manual addition':''}</label>
        <a href={'#cases/'+r.id}>{r.number} / {r.title}</a> {' '}{r.location} / {label(r.status)}
        <p>{r.description}</p>
      </article>)}
      {report.editable ? <fieldset disabled={busy}>
        <label>Add missed case by case number<input value={number} onChange={e=>enter(e.target.value)}/></label>
        <label>Review notes<textarea maxLength={6000} value={notes} onChange={e=>write(e.target.value)}/></label>
        <p>Save to recalculate counts before leaving. Completing review permanently locks the selection and statistics.</p>
        <div className="discovery-tools">
          <button onClick={()=>save()}>Save and recalculate</button>
          <button className="primary" disabled={!!number || report.changed}
            onClick={()=>save(true)}>Save reviewed report</button>
        </div>
      </fieldset>:<p>Review notes / {report.notes || 'None'}</p>}
    </>}
  </section>
}

