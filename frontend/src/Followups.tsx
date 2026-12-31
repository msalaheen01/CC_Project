import { useState } from 'react'
import { api } from './api'
import { Form, Heading, Empty, Load } from './ui'
import { stamp, label } from './helpers'
import './followups.css'

const base = 'mail/followups/'
const kinds: Record<string, string> = {
  investigating: 'Still investigating',
  documents: 'Documents or information requested',
  progress: 'Substantive progress update',
  resolution: 'Agency reports resolution',
  acknowledgment: 'Acknowledgment only',
  uncertain: 'Other or uncertain',
}
interface Review {
  id: number
  kind: string
  text: string
  reviewer: string
  at: string
  decision: string
  by: string
  decided: string
  suggestion: string | null
  default_date: string
  action: string
  planned: string
  task: number | null
  task_status: string
}
interface Entry {
  id: number
  case: number
  number: string
  constituent: string
  issue: string
  agency: string
  subject: string
  owner: string
  sender: string
  state: string
  due: string
  overdue: number
  workday: string | null
  thread: number | null
  sent: string
  text: string
  ended: string | null
  ended_by: string
  evidence: string
  reason: string
  reviews: Review[]
  pending: { id: number; text: string; sent: string }[]
  history: { text: string; sent: string; inbound: boolean }[]
}
const suggested = (w: Entry) => w.reviews.some((r) => r.suggestion && !r.decision)
function EntryCard({ w, refresh }: { w: Entry; refresh: () => void }) {
  const [mode, set] = useState('')
  const [key] = useState(() => crypto.randomUUID())
  const save = async (data: object) => {
    await api(base + w.id + '/', data)
    refresh()
  }
  const plan = [...w.reviews].reverse().find((r) => r.kind === 'investigating' && r.planned)
  return <article className="panel pad follow">
    <div className="actions">
      <a href={'#cases/' + w.case}>{w.number} · {w.issue}</a>
      <span>{w.constituent}</span>
      <strong className={w.state === 'overdue' ? 'high' : ''}>{label(w.state)} {w.overdue > 0 && '· ' + w.overdue + ' days late'}</strong>
    </div>
    <h2>{w.agency} · {w.subject}</h2>
    <div className="actions">
      <span>Original due {w.due}</span>
      <span>{w.owner}</span>
      {!w.ended && <strong>{w.workday ? (w.overdue ? 'Carried to ' : 'Scheduled workday ') + w.workday : 'No available shift · supervisor review'}</strong>}
    </div>
    <p>{w.ended ? w.reason : w.pending.length ? 'Review agency response' : plan ? plan.action + ' · planned ' + plan.planned : 'Awaiting agency response · follow up if unanswered'}</p>
    <small>Sent by {w.sender} · {stamp(w.sent)} · {w.text}</small>
    {w.ended && <p>{w.ended_by} · {stamp(w.ended)} · {w.evidence}</p>}
    <details>
      <summary>Logged conversation #{w.id}</summary>
      {w.history.map((m, i) => <p key={i}><strong>{m.inbound ? 'Agency' : 'Office'} · {stamp(m.sent)}</strong> {m.text}</p>)}
    </details>
    {w.thread && <a href={'#mail/' + w.thread}>Open mail thread</a>}
    {w.pending.map((m) => <section key={m.id}>
      <p>{stamp(m.sent)} · {m.text}</p>
      <Form submit="Record response" save={(f) => save({ operation: 'review', message: m.id, ...f })}>
        <label>Response type<select name="kind" required defaultValue="">
          <option value="">Choose a response</option>
          {Object.entries(kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select></label>
      </Form>
    </section>)}
    {w.reviews.map((r) => <section key={r.id}>
      <strong>{kinds[r.kind]}</strong> · {r.text}
      <small>{r.reviewer} · {stamp(r.at)}</small>
      {r.decision && <p>{r.decision === 'approve' ? 'Approved' : 'Dismissed'} by {r.by} · {stamp(r.decided)} · {r.action} {r.planned} {r.task && <a href="#tasks">Task #{r.task} · {r.task_status}</a>}</p>}
      {r.suggestion && !r.decision && <>
        <Form submit="Approve suggestion" save={(f) => save({ operation: 'approve', review: r.id, ...f })}>
          <div className="grid">
            <label>Suggested action<input name="action" required maxLength={200} defaultValue={r.suggestion} /></label>
            <label>Planned date<input type="date" name="planned" required defaultValue={r.default_date} /></label>
          </div>
          <small>{r.kind === 'documents' ? 'Creates a document task for the current owner.' : 'Records a plan on this reminder. Original due date stays unchanged.'}</small>
        </Form>
        <Form submit="Dismiss suggestion" save={() => save({ operation: 'dismiss', review: r.id })}>
          <small>Dismissal leaves the inquiry outstanding.</small>
        </Form>
      </>}
      {r.kind === 'resolution' && !w.ended && <Form submit="Accept resolution of inquiry" save={(f) => save({ operation: 'resolve', review: r.id, ...f })}>
        <label>Evidence assessment<input name="action" required maxLength={200} /></label>
        <small>The case stays open.</small>
      </Form>}
    </section>)}
    {!w.ended && (!mode ? <div className="actions">
      <button onClick={() => set('send')}>Send follow-up</button>
      <button onClick={() => set('cancel')}>Cancel inquiry</button>
    </div> : <Form cancel={() => set('')} submit={mode === 'send' ? 'Send locally' : 'Confirm cancellation'}
      save={(f) => save({ operation: mode, ...f, client_id: mode === 'send' ? key : undefined })}>
      {mode === 'send' ? <label>Inquiry to {w.agency}<textarea required name="body" /></label> :
        <label>Cancellation reason<input required name="action" maxLength={200} /></label>}
    </Form>)}
  </article>
}

export default function Followups({ id }: { id?: string }) {
  const [version, update] = useState(0)
  const [status, filter] = useState(id ? 'All' : 'Outstanding')
  const [query, search] = useState('')
  const [agency, choose] = useState('')
  const [date, pick] = useState('')
  return <>
    <Heading title="Follow-ups">{id && <a href="#follow-ups">All follow-ups</a>}
      <button onClick={() => update(version + 1)}>Refresh</button>
    </Heading>
    <Load<Entry[]> key={version} url={base}>{(rows) => {
      const visible = rows.filter((w) => (!id || String(w.id) === id) &&
        (!agency || agency === w.agency) && (!date || date === w.due) &&
        [w.number, w.issue, w.constituent].join(' ').toLowerCase().includes(query.toLowerCase()) &&
        (status === 'All' || status === label(w.state) ||
          (status === 'Outstanding' && (!w.ended || suggested(w))) ||
          (status === 'Awaiting response' && !w.ended && !w.pending.length) ||
          (status === 'Pending review' && w.pending.length) ||
          (status === 'Suggestions' && suggested(w)) ||
          (status === 'No shift' && !w.ended && !w.workday) ||
          (status === 'History' && w.ended)))
      return <>
        {!id && <div className="panel pad grid">
          <label>Case or constituent<input type="search" value={query} onChange={(e) => search(e.target.value)} /></label>
          <label>Agency<select value={agency} onChange={(e) => choose(e.target.value)}>
            <option value="">All agencies</option>
            {[...new Set(rows.map((w) => w.agency))].sort().map((a) => <option key={a}>{a}</option>)}
          </select></label>
          <label>Status<select value={status} onChange={(e) => filter(e.target.value)}>
            {['Outstanding', 'Overdue', 'Today', 'Upcoming', 'Pending review', 'Suggestions', 'Awaiting response', 'No shift', 'History', 'All'].map((s) => <option key={s}>{s}</option>)}
          </select></label>
          <label>Original due date<input type="date" value={date} onChange={(e) => pick(e.target.value)} /></label>
        </div>}
        {visible.length ? visible.map((w) => <EntryCard key={w.id} w={w} refresh={() => update(version + 1)} />) : <Empty>No matching follow-ups.</Empty>}
      </>
    }}</Load>
  </>
}

