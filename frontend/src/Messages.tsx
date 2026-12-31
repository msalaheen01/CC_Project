import { useEffect, useState } from 'react'
import { api } from './api'
import { Form, Load, Heading, Empty } from './ui'
import { label, lookup, refs, stamp } from './helpers'
import type { Context, Ref } from './types'
import './messages.css'

const base = 'messages/'
const kinds: Record<string, string> = {
  assignment: 'Case assignment', task: 'Task', update: 'Request case update',
  cm_referral: 'Council Member referral', cm_monitoring: 'Council Member monitoring',
  handoff: 'Permanent handoff', cover: 'Temporary coverage',
}
type Brief = { obligations: string; correspondence: string; deadlines: string }
interface Action extends Brief {
  id: number
  kind: string
  actor: number
  staff: number
  current_staff: number
  at: string
  status: string
  task: number | null
  deadline: string | null
  instruction: string
}
interface Post {
  id: number
  body: string
  author: number
  sent: string
  channel: number | null
  parent: number | null
  recipient: number | null
  case: number | null
  title: string
  mentions: number[]
  unread: boolean
  actions: Action[]
}
interface Notice extends Brief {
  id: number
  own: boolean
  staff: string
  by: string
  at: string
  acknowledged: string | null
  ended: string | null
  urgent: boolean
  off_hours: boolean
  next_shift: string | null
  working: boolean
  case: number | null
  title: string
  reason: string
  return_due: string | null
  handoff: string
}
interface Box { posts: Post[]; channels: Ref[]; cases: Ref[]; notices: Notice[] }
type Save = (path: string, fields: object) => Promise<void>

export function MessageCount({ path }: { path: string }) {
  const [count, set] = useState(0)
  useEffect(() => {
    let active = true
    const refresh = () => api<{ unread: number; pending: number }>(base + 'count/')
      .then((r) => { if (active) set(r.unread + r.pending) })
      .catch(() => { if (active) set(0) })
    void refresh()
    const timer = window.setInterval(refresh, 60000)
    window.addEventListener('office-change', refresh)
    return () => {
      active = false
      window.clearInterval(timer)
      window.removeEventListener('office-change', refresh)
    }
  }, [path])
  return count ? <b aria-hidden="true" className="msg-count">{count}</b> : null
}

function RecordSummary({ action: a, staff }: { action: Action; staff: Ref[] }) {
  return <div className="msg-record">
    <strong>{kinds[a.kind]} · {label(a.status)}</strong>
    <p>{a.instruction}</p>
    <small>Recorded by {lookup(staff, a.actor)} · {stamp(a.at)} · Assigned to {lookup(staff, a.current_staff)}</small>
    {a.deadline && <small>{a.kind === 'cover' ? 'Return by' : 'Deadline'} {stamp(a.deadline)}</small>}
    {a.task && <a href="#tasks">View tasks · #{a.task}</a>}
    {a.obligations && <BriefText data={a} />}
  </div>
}

function BriefText({ data }: { data: Brief }) {
  return <div className="msg-brief">
    <p><strong>Outstanding</strong> {data.obligations}</p>
    <p><strong>Correspondence</strong> {data.correspondence}</p>
    <p><strong>Deadlines</strong> {data.deadlines}</p>
  </div>
}

export function CaseMessages({ id, staff }: { id: string; staff: Ref[] }) {
  return <section className="panel pad">
    <div className="bar">
      <h2>Internal discussion</h2>
      <a href={'#messages/case-' + id}>Discuss case</a>
    </div>
    <Load<Post[]> url={base + '?case=' + id}>{(rows) => rows.length ?
      rows.map((p) => <div className="entry" key={p.id}>
        <a href={'#messages/' + p.id}>{lookup(staff, p.author)} · {stamp(p.sent)}</a>
        <p>{p.body}</p>
        {p.actions.map((a) => <RecordSummary key={a.id} action={a} staff={staff} />)}
      </div>) : <small>No linked discussions.</small>}
    </Load>
  </section>
}

function CaseChoice({ cases, initial, required }: { cases: Ref[]; initial?: string; required?: boolean }) {
  return <label>Linked case
    <select name="case" defaultValue={initial ?? ''} required={required}>
      <option value="">{required ? 'Choose case' : 'No case · general discussion'}</option>
      {refs(cases)}
    </select>
  </label>
}

function Composer({ box, staff, room, parent, initial, save, cancel }: {
  box: Box; staff: Ref[]; room: string; parent?: number; initial?: string; save: Save; cancel?: () => void
}) {
  const [mentions, set] = useState<number[]>([])
  const direct = room.startsWith('d')
  const destination = Number(room.slice(1))
  return <Form submit={parent ? 'Post reply' : 'Send message'} cancel={cancel} save={(f) =>
    save('', { body: f.body, case: f.case || undefined, mentions,
      ...(parent ? { parent } : direct ? { recipient: destination } : { channel: destination }) })}>
    <label>{parent ? 'Thread reply' : 'Internal message'}
      <textarea name="body" required maxLength={4000} rows={2} placeholder="Write a fictional office message…" />
    </label>
    <div className="grid">
      {!parent && <CaseChoice cases={box.cases} initial={initial} />}
      <label>Mention staff
        <select value="" onChange={(e) => set([...mentions, Number(e.target.value)])}>
          <option value="" disabled>@ Add a mention</option>
          {refs(staff.filter((s) => !mentions.includes(s.id) && (!direct || destination === s.id)))}
        </select>
      </label>
    </div>
    {mentions.map((n) => <button type="button" key={n} onClick={() => set(mentions.filter((i) => i !== n))}>
      @{lookup(staff, n)} ×
    </button>)}
    <small>Link the case before including case details. Linked messages require case access.</small>
  </Form>
}

function Convert({ post, ctx, save, cancel }: { post: Post; ctx: Context; save: Save; cancel: () => void }) {
  const [kind, choose] = useState('task')
  const handoff = ['cover', 'handoff'].includes(kind)
  const transfer = handoff || kind === 'assignment'
  const people = ctx.catalog.staff.filter((s) =>
    (!post.recipient || [post.author, post.recipient].includes(s.id)) &&
    (transfer ? s.can_assign : ctx.user.role !== 'liaison' || s.id === ctx.user.staff))
  return <Form submit={transfer ? 'Confirm ownership change' : 'Confirm action'} cancel={cancel}
    save={(f) => save(post.id + '/convert/', { ...f, kind, confirm: true,
      deadline: f.deadline ? new Date(f.deadline).toISOString() : undefined })}>
    <div className="grid">
      <label>Action type<select value={kind} onChange={(e) => choose(e.target.value)}>
        {Object.entries(kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select></label>
      <label>Responsible staff<select key={kind} name="staff" required defaultValue="">
        <option value="">Choose staff</option>{refs(people)}
      </select></label>
    </div>
    <label>{handoff ? 'Case summary' : 'Requested action'}
      <input name="instruction" required maxLength={200} />
    </label>
    <label>{kind === 'cover' ? 'Return by' : 'Deadline'} · local time
      <input type="datetime-local" name="deadline" required={['task', 'update', 'cover'].includes(kind)} />
    </label>
    {handoff && <Load<Brief> url={base + post.case + '/handoff/'}>{(b) => <>
      <label>Outstanding obligations<textarea required name="obligations" defaultValue={b.obligations} /></label>
      <label>Relevant correspondence<textarea required name="correspondence" defaultValue={b.correspondence} /></label>
      <label>Pending deadlines<textarea required name="deadlines" defaultValue={b.deadlines} /></label>
    </>}</Load>}
    <small>{transfer ? 'Ownership and case access change immediately. Temporary cover requires a confirmed return.' :
      'This creates a case record. Include only details suitable for the case team.'}</small>
  </Form>
}

function Notices({ rows, save }: { rows: Notice[]; save: Save }) {
  const [history, set] = useState(false)
  const visible = rows.filter((n) => history || !n.acknowledged || (!n.ended && (n.urgent || n.return_due)))
    .sort((a, b) => Number(!!(b.working && b.off_hours && !b.acknowledged)) - Number(!!(a.working && a.off_hours && !a.acknowledged)))
  return <>
    <div className="bar"><h2>Assignments & coverage</h2>
      <button onClick={() => set(!history)}>{history ? 'Pending only' : 'Include reviewed'}</button>
    </div>
    <small>Acknowledging confirms receipt. It does not complete work.</small>
    {!visible.length && <Empty>No waiting assignments.</Empty>}
    {visible.map((n) => <article key={n.id} className="msg-item">
      <div className="actions">
        {n.urgent && <strong className="high">High priority · review coverage</strong>}
        {n.off_hours && !n.ended && <b className="msg-pill">{n.working ? 'Start of shift' :
          n.next_shift ? 'Next shift · ' + stamp(n.next_shift) : 'No scheduled shift'}</b>}
        {n.ended && <small>Transferred · {stamp(n.ended)}</small>}
      </div>
      {n.case ? <a href={'#cases/' + n.case}>{n.title}</a> : <strong>{n.title}</strong>}
      <small>{n.by} assigned {n.staff} · {stamp(n.at)} {n.off_hours && '· outside shift'}</small>
      <p>{n.reason}</p>
      {n.handoff && <BriefText data={{ ...n, obligations: n.handoff }} />}
      {n.acknowledged ? <small>Acknowledged {stamp(n.acknowledged)}</small> :
        n.own ? <Form submit="Acknowledge receipt" save={() => save(n.id + '/ack/', { confirm: true })}>{null}</Form> :
          <strong>Awaiting acknowledgment</strong>}
      {n.return_due && !n.ended && <Form submit="Confirm return to previous owner" save={() => save(n.id + '/return/', { confirm: true })}>
        <strong>Temporary coverage · return by {stamp(n.return_due)}</strong>
      </Form>}
    </article>)}
  </>
}


function roomOf(p: Post, me: number | null) {
  return p.channel ? 'c' + p.channel : 'd' + (p.author === me ? p.recipient : p.author)
}

function Discussion({ p, box, ctx, save }: { p: Post; box: Box; ctx: Context; save: Save }) {
  const [mode, set] = useState('')
  const { staff } = ctx.catalog
  const me = ctx.user.staff
  const close = () => set('')
  return <article className={'msg-item' + (p.unread ? ' msg-new' : '') + (p.parent ? ' msg-thread' : '')}>
    <div className="actions">
      <strong>{lookup(staff, p.author)}</strong>
      <a href={'#messages/' + p.id}>{stamp(p.sent)}</a>
      {p.unread && <b className="msg-pill">Unread</b>}
      {p.parent && <a href={'#messages/' + p.parent}>Original message</a>}
    </div>
    {p.case && <a href={'#cases/' + p.case}>{p.title}</a>}
    <p>{p.mentions.map((n) => <b key={n}>@{lookup(staff, n)} </b>)}{p.body}</p>
    {p.actions.map((a) => <RecordSummary key={a.id} action={a} staff={staff} />)}
    {!mode && <div className="actions">
      {p.unread && <Form submit="Mark read" save={() => save(p.id + '/read/', {})}>{null}</Form>}
      <button onClick={() => set('reply')}>Reply</button>
      {p.case ? <button onClick={() => set('convert')}>Create action</button> :
        !p.parent && (p.author === me || ctx.user.role !== 'liaison') &&
          <button onClick={() => set('link')}>Link case</button>}
    </div>}
    {mode === 'link' && <Form submit="Confirm case link" cancel={close}
      save={(f) => save(p.id + '/link/', { ...f, confirm: true })}>
      <CaseChoice cases={box.cases} required />
      <small>Applies to this conversation and its replies. Anyone without case access will lose visibility.</small>
    </Form>}
    {mode === 'reply' && <Composer box={box} room={roomOf(p, me)} parent={p.parent || p.id}
      staff={staff.filter((s) => s.id !== me)} save={save} cancel={close} />}
    {mode === 'convert' && <Convert ctx={ctx} post={p} save={save} cancel={close} />}
  </article>
}

export default function Messages({ ctx, id }: { ctx: Context; id?: string }) {
  const [room, open] = useState(id === 'assignments' ? id : id ? 'focus' : 'inbox')
  const [query, search] = useState('')
  const [version, update] = useState(0)
  const [feedback, tell] = useState('')
  const me = ctx.user.staff
  const manager = ctx.user.role !== 'liaison'
  const staff = ctx.catalog.staff.filter((s) => s.id !== me)
  const initial = id?.startsWith('case-') ? id.slice(5) : undefined
  const save: Save = async (path, fields) => {
    await api(base + path, fields)
    tell(path.endsWith('convert/') ? 'Case record created.' : path.endsWith('ack/') ?
      'Receipt acknowledged.' : path ? 'Saved.' : 'Message posted.')
    window.dispatchEvent(new Event('office-change'))
    update(version + 1)
  }
  return <>
    <Heading title="Messages"><button onClick={() => update(version + 1)}>Refresh</button></Heading>
    {feedback && <p role="status">{feedback}</p>}
    <Load<Box> key={version} url={base}>{(box) => {
      const { posts, notices, channels } = box
      const focus = posts.find((p) => p.id === Number(id))
      const thread = focus?.parent || focus?.id
      const current = room === 'focus' ? (focus ? roomOf(focus, me) : 'c' + channels[0]?.id) : room
      const allRooms = [...channels.map((c) => ['c' + c.id, '# ' + c.name]),
        ...staff.map((s) => ['d' + s.id, lookup(staff, s.id)])]
      const unread = posts.filter((p) => p.unread)
      const pending = notices.filter((n) => !n.acknowledged && n.own)
      const waiting = posts.filter((p) => p.actions.some((a) => !['cancelled', 'completed', 'removed', 'transferred', 'returned', 'acknowledged'].includes(a.status)))
      const matching = query.trim() ? posts.filter((p) =>
        [p.body, p.title, lookup(ctx.catalog.staff, p.author), ...p.actions.map((a) => a.instruction)]
          .join(' ').toLowerCase().includes(query.trim().toLowerCase())) :
        room === 'inbox' ? unread : room === 'requests' ? waiting : room === 'focus' ?
          posts.filter((p) => initial ? String(p.case) === initial : p.id === thread || p.parent === thread) :
          posts.filter((p) => roomOf(p, me) === room)
      const rows = matching.filter((p) => !matching.some((q) => q.id === p.parent))
        .reverse().flatMap((p) => [p, ...matching.filter((q) => q.parent === p.id)])
      const tab = (key: string, name: string, count = 0) => <button key={key} aria-pressed={key === room}
        onClick={() => { open(key); search(''); tell('') }}>{name}{count > 0 && <b>{count}</b>}</button>
      const heading = query ? 'Search results' : room === 'focus' ? 'Linked discussion' :
        room === 'inbox' ? 'Notifications' : room === 'requests' ? 'Open requests' :
        allRooms.find(([k]) => k === room)?.[1]
      return <div className="msg-layout">
        <div className="msg-rail">
          <strong>Office · simulated</strong>
          {me && tab('inbox', 'Notifications', unread.length + pending.length)}
          {me && tab('requests', 'Open requests', waiting.length)}
          {tab('assignments', 'Assignments', pending.length)}
          {me && <>
            <small>Channels</small>
            {allRooms.filter(([key]) => key.startsWith('c')).map(([key, name]) =>
              tab(key, name, unread.filter((p) => roomOf(p, me) === key).length))}
          </>}
          {manager && tab('configure', 'Manage channels')}
          {me && <>
            <small>Direct messages</small>
            {allRooms.filter(([key]) => key.startsWith('d')).map(([key, name]) =>
              tab(key, name, unread.filter((p) => roomOf(p, me) === key).length))}
          </>}
        </div>
        <div className="msg-main">
          {me && <input type="search" aria-label="Search messages" placeholder="Search messages, staff or cases"
            value={query} onChange={(e) => search(e.target.value)} />}
          {!query && room === 'configure' ? <Form submit="Save channel" save={(f) =>
            save((f.id ? f.id + '/' : '') + 'channel/', { name: f.name })}>
            <label>Channel<select name="id"><option value="">New channel</option>{refs(channels)}</select></label>
            <label>Channel name<input required name="name" maxLength={70} /></label>
          </Form> : <>
            {!query && (room === 'assignments' || room === 'inbox' || !me) && <Notices rows={notices} save={save} />}
            {me && (room !== 'assignments' || query) && <>
              <h2>{heading}</h2>
              {!query && (room.startsWith('c') || room.startsWith('d') || (room === 'focus' && initial)) &&
                <Composer key={room} box={box} staff={staff} room={current} initial={room === 'focus' ? initial : undefined} save={save} />}
              {rows.length ? rows.map((p) => <Discussion key={p.id} p={p} ctx={ctx} box={box} save={save} />) :
                <Empty>No messages here.</Empty>}
            </>}
          </>}
        </div>
      </div>
    }}</Load>
  </>
}

