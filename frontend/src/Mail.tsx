import { useState } from 'react'
import { api } from './api'
import { Form, Heading, Empty, Load, ErrorBox } from './ui'
import { go, stamp, refs, msg } from './helpers'
import type { Ref } from './types'
import './mail.css'

interface Letter {
  inquiry: boolean
  id: number
  sender: string
  recipient: string
  cc: string[]
  inbound: boolean
  unread: boolean
  body: string
  sent_at: string
  references: string[]
  logged: boolean
  pending: boolean
}
interface Choice {
  id: number
  title: string
  reasons: string[]
  score: number
}
interface Thread {
  windows?: { id: number; label: string }[]
  dependencies?: { id: number; dependencies__id: number; dependencies__description: string }[]
  id: number
  subject: string
  agency: string
  correspondent: string
  revision: number
  state: 'linked' | 'unmatched' | 'review' | 'restricted'
  linked: Pick<Choice, 'id' | 'title'> | null
  messages: Letter[]
  references: string[]
}
interface Detail extends Thread {
  choices: Choice[]
  changes: {
    at: string
    reason: string
    previous: number | null
    target: number
    excluded: number[]
  }[]
}
interface Box {
  address: string
  threads: Thread[]
}
const base = (id: number) => 'mail/' + id + '/'
const status = {
  linked: 'Linked',
  unmatched: 'Unmatched',
  review: 'Needs review',
  restricted: 'Case unavailable',
}
const unread = (t: Thread) => t.messages.some((m) => m.unread)
const latest = (t: Thread) => t.messages[t.messages.length - 1]

function Existing({ thread, caseId }: { thread: Thread; caseId?: number }) {
  const deps = thread.dependencies?.filter((d) => d.id === caseId)
  if (!deps?.length) return null
  return <label>Agency dependency
    <select name="existing">
      <option value="">New request</option>
      {deps.map((d) => <option key={d.dependencies__id} value={d.dependencies__id}>{d.dependencies__description}</option>)}
    </select>
  </label>
}

function Draft({
  agencies,
  thread,
  inbound,
  done,
  cancel,
}: {
  agencies?: Ref[]
  thread?: Thread
  inbound: boolean
  done: (id: number) => void
  cancel: () => void
}) {
  const [key] = useState(() => crypto.randomUUID())
  const [purpose, choose] = useState('')
  return (
    <Form
      submit={inbound ? 'Receive locally' : 'Send locally'}
      cancel={cancel}
      save={async (fields) => {
        const data = await api<{ id: number }>(thread ? base(thread.id) + 'reply/' : 'mail/', {
          ...fields,
          existing: fields.existing || undefined,
          inquiry: purpose !== '',
          following: Number(purpose) || undefined,
          inbound,
          client_id: key,
          cc: fields.cc
            .split(',')
            .map((x) => x.trim())
            .filter(Boolean),
        })
        done(data.id)
      }}
    >
      <h2>{inbound ? 'Simulate incoming mail' : thread ? 'Reply' : 'New message'}</h2>
      {!inbound && <>
        <label>Message purpose
          <select value={purpose} onChange={(e) => choose(e.target.value)}>
            <option value="">General correspondence</option>
            <option value="new">New agency inquiry</option>
            {thread?.windows?.map((w) => <option key={w.id} value={w.id}>Follow up #{w.id} · {w.label}</option>)}
          </select>
        </label>
        {purpose && <small>Due five business days from sending. Logging a new inquiry adds the agency as supporting if missing.</small>}
        {thread && purpose === 'new' && <Existing thread={thread} caseId={thread.linked?.id} />}
      </>}
      {thread ? (
        <small>
          {inbound ? 'From' : 'To'} {thread.correspondent} · {thread.subject}
        </small>
      ) : (
        <>
          <label>
            Agency
            <select name="agency" required defaultValue="">
              <option value="">Choose agency</option>
              {refs(agencies!.filter((a) => a.is_active !== false))}
            </select>
          </label>
          <label>
            Agency email ({inbound ? 'from' : 'to'})
            <input
              required
              name="correspondent"
              type="email"
              placeholder="desk@agency.example.test"
            />
          </label>
          <label>
            Subject
            <input required maxLength={200} name="subject" />
          </label>
        </>
      )}
      <label>
        CC
        <input name="cc" placeholder="Comma-separated .test addresses" />
      </label>
      <label>
        Message
        <textarea
          required
          name="body"
          rows={5}
          maxLength={20000}
          placeholder="Fictional details only. Include identifiers like Ref: AB-123 or 311 #456 when known."
        />
      </label>
    </Form>
  )
}

function Association({ t, refresh }: { t: Detail; refresh: () => void }) {
  const [selected, select] = useState(0)
  const [correct, setCorrect] = useState(false)
  const [query, search] = useState('')
  const held = t.state === 'review'
  if (t.state === 'restricted')
    return (
      <div className="association warning">
        Case access unavailable. Automatic logging is suspended.
      </div>
    )
  const matches = t.choices.filter((c) => c.title.toLowerCase().includes(query.toLowerCase()))
  return (
    <div className={'association ' + (held ? 'warning' : '')}>
      {t.linked ? (
        <>
          <a href={'#cases/' + t.linked.id}>{t.linked.title}</a>
          {held ? (
            <p>
              <strong>Logging paused.</strong> Check conflicting identifiers or changed access.
              Review all held messages below before continuing.
            </p>
          ) : (
            <small>
              New replies log automatically. Review and constituent updates remain separate.
            </small>
          )}
          {!held && !correct && <button onClick={() => setCorrect(true)}>Correct link</button>}
        </>
      ) : (
        <>
          <strong>Unmatched · Confirm a case</strong>
          <small>The latest message and any marked inquiries will be copied. Future replies log automatically.</small>
          {t.messages.some((m) => m.inquiry) && <small>Confirming adds {t.agency} as a supporting agency if missing.</small>}
        </>
      )}
      {(!t.linked || correct || held) && (
        <Form
          submit={held ? 'Resolve and resume' : correct ? 'Move logged messages' : 'Confirm link'}
          cancel={correct ? () => setCorrect(false) : undefined}
          save={async (f) => {
            await api(base(t.id) + 'link/', { ...f, existing: f.existing || undefined, revision: t.revision })
            refresh()
          }}
        >
          <label>
            Find case
            <input
              type="search"
              placeholder="Name, title or case number"
              value={query}
              onChange={(e) => search(e.target.value)}
            />
          </label>
          <div className="choices" key={query}>
            {matches.length ? (
              matches.map((c) => (
                <label key={c.id} className="check">
                  <input type="radio" name="case" value={c.id} required onChange={() => select(c.id)} />
                  <span>
                    {c.title}
                    <small>{c.reasons.join(' · ') || 'Manual selection'}</small>
                  </span>
                </label>
              ))
            ) : (
              <small>No accessible cases found.</small>
            )}
          </div>
          {!t.linked && latest(t).inquiry && <Existing thread={t} caseId={selected} />}
          {t.linked && (
            <>
              <small>Changing case moves all previously logged messages together.</small>
              <label>
                Reason for review or correction
                <input required name="reason" />
              </label>
            </>
          )}
          {held && (
            <label>
              Held messages
              <select required name="exclude" defaultValue="">
                <option value="">Choose after review</option>
                <option value="true">Keep in mailbox only</option>
                <option value="false">Log all to selected case</option>
              </select>
            </label>
          )}
        </Form>
      )}
      {t.changes.length > 0 && (
        <details>
          <summary>Link history ({t.changes.length})</summary>
          {t.changes.map((c) => (
            <small key={c.at}>
              {stamp(c.at)} · {c.previous ? '#' + c.previous + ' → ' : ''}#{c.target} ·{' '}
              {c.reason || 'Confirmed'}{' '}
              {c.excluded.length > 0 && ' · Mailbox only: ' + c.excluded.join(', ')}
            </small>
          ))}
        </details>
      )}
    </div>
  )
}

function Reader({ t, refresh }: { t: Detail; refresh: () => void }) {
  const [draft, set] = useState<null | boolean>(null)
  const [error, fail] = useState('')
  if (t.state === 'restricted') return <p>Case access unavailable. Conversation restricted.</p>
  return (
    <>
      <h2>{t.subject}</h2>
      <small>{[t.agency, ...t.references].join(' · ')}</small>
      <div className="actions">
        <button className="primary" onClick={() => set(false)}>
          Reply
        </button>
        <button onClick={() => set(true)}>Simulate response</button>
        {t.messages.some((m) => m.inbound) && (
          <button
            onClick={async () => {
              try {
                await api(base(t.id) + 'read/', { unread: !unread(t) })
                refresh()
              } catch (e) {
                fail(msg(e))
              }
            }}
          >
            {unread(t) ? 'Mark read' : 'Mark unread'}
          </button>
        )}
      </div>
      {error && <ErrorBox text={error} />}
      {draft !== null && (
        <Draft
          key={String(draft)}
          thread={t}
          inbound={draft}
          done={refresh}
          cancel={() => set(null)}
        />
      )}
      <Association t={t} refresh={refresh} />
      {t.windows?.map((w) => <p key={w.id}><a href={'#follow-ups/' + w.id}>Review responses and follow up #{w.id}</a> · {w.label}</p>)}
      {[...t.messages].reverse().map((m) => (
        <div className="letter" key={m.id}>
          <small>
            {stamp(m.sent_at)} ·{' '}
            {m.pending ? 'Held for review' : m.logged ? 'Logged to case' : 'Mailbox only'}
            {m.unread ? ' · Unread' : ''}
          </small>
          <strong>{m.sender}</strong>
          <small>
            To {m.recipient}
            {m.cc.length ? ' · CC ' + m.cc.join(', ') : ''}
          </small>
          <p>{m.body}</p>
          <small>{m.references.join(' · ')}</small>
        </div>
      ))}
    </>
  )
}

export default function Mail({ id, agencies }: { id?: string; agencies: Ref[] }) {
  const [revision, bump] = useState(0)
  const [folder, choose] = useState('All')
  const [filter, set] = useState('')
  const [query, search] = useState('')
  const refresh = () => bump((n) => n + 1)
  return (
    <Load<Box> key={id} url={'mail/?refresh=' + revision}>
      {(box) => {
        const list = box.threads
          .filter(
            (t) =>
              (folder === 'All' || t.messages.some((m) => m.inbound === (folder === 'Inbox'))) &&
              (!filter || (filter === 'unread' ? unread(t) : filter === t.state)) &&
              [
                t.subject,
                t.agency,
                t.correspondent,
                t.linked?.title,
                ...t.messages.flatMap((m) => [m.body, m.sender, m.recipient, ...m.cc]),
              ]
                .join(' ')
                .toLowerCase()
                .includes(query.toLowerCase()),
          )
          .sort((a, b) => (latest(b)?.id ?? 0) - (latest(a)?.id ?? 0))
        return (
          <>
            <Heading title="Simulated Outlook">
              <div className="actions">
                <a className="primary" href="#mail/new">
                  New message
                </a>
                <a href="#mail/incoming">Simulate incoming</a>
              </div>
            </Heading>
            <p>{box.address} · Fictional mail only. Nothing leaves this workspace.</p>
            <div className="mailbox">
              <div className="folders">
                <div className="actions">
                  {['All', 'Inbox', 'Sent'].map((f) => (
                    <button key={f} aria-pressed={folder === f} onClick={() => choose(f)}>
                      {f}
                    </button>
                  ))}
                </div>
                <input
                  aria-label="Search mail"
                  type="search"
                  placeholder="Search mail"
                  value={query}
                  onChange={(e) => search(e.target.value)}
                />
                <select
                  aria-label="Filter conversations"
                  value={filter}
                  onChange={(e) => set(e.target.value)}
                >
                  <option value="">All conversations</option>
                  <option value="unread">Unread</option>
                  {Object.entries(status).map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
                </select>
                {list.length ? (
                  list.map((t) => (
                    <a
                      key={t.id}
                      aria-current={String(t.id) === id ? 'page' : undefined}
                      href={'#mail/' + t.id}
                    >
                      <small>
                        {t.messages.length > 0 && stamp(latest(t).sent_at)} · {t.messages.length}
                      </small>
                      {unread(t) && '● '}
                      {t.subject}
                      <small>{t.agency}</small>
                      <span className={t.state}>{status[t.state]}</span>
                    </a>
                  ))
                ) : (
                  <Empty>No conversations here.</Empty>
                )}
              </div>
              <div className="reader">
                {id === 'new' || id === 'incoming' ? (
                  <Draft
                    agencies={agencies}
                    inbound={id === 'incoming'}
                    done={(n) => go('mail/' + n)}
                    cancel={() => go('mail')}
                  />
                ) : Number(id) > 0 ? (
                  <Load<Detail> url={base(Number(id))}>
                    {(t) => <Reader t={t} refresh={refresh} />}
                  </Load>
                ) : (
                  <Empty>Select a conversation to read, reply or link it to a case.</Empty>
                )}
              </div>
            </div>
          </>
        )
      }}
    </Load>
  )
}
