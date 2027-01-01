import { useEffect, useState } from 'react'
import { api } from './api'
import { msg } from './helpers'
import { Load } from './ui'
import './letters.css'
import Writing from './Writing'

type Row = {
  id: number
  case: number
  number: string
  constituent: string
  staff: string
  category: string
  state: string
  review: string
  version: number
  created: string
  modified: string
  finalized: string | null
  serial: number
}
export type Content = Record<
  | 'office'
  | 'date'
  | 'recipient'
  | 'address'
  | 'salutation'
  | 'issue'
  | 'opening'
  | 'body'
  | 'outcome'
  | 'wording'
  | 'closing'
  | 'signature',
  string
> & {
  confirmed: boolean
  modules: { title: string; enabled: boolean; text: string }[]
}
type Letter = Row & {
  content: Content
  can_review: boolean
  writing: 'off' | 'mock' | 'openai'
  history: { action: string; by: string; comment: string; version: number; at: string }[]
}
type Sources = {
  rows: Row[]
  outcomes: Record<string, string>
}
type Log = { rows: Row[]; options: Record<string, string[]>; counts: Record<string, number> }
const choices = (items: string[]) => items.map((x) => <option key={x}>{x}</option>)
const timeZone = 'America/New_York'
const localDate = new Intl.DateTimeFormat('sv-SE', { timeZone, dateStyle: 'short' })
const localStamp = new Intl.DateTimeFormat('en-US', {
  timeZone, dateStyle: 'medium', timeStyle: 'short',
})
const day = (s: string) => localDate.format(new Date(s))
const stamp = (s: string) => localStamp.format(new Date(s)) + ' ET'

export function LetterLog() {
  const [month] = useState(() => localDate.format(new Date()).slice(0, 7))
  const [filters, set] = useState<Record<string, string>>({ month })
  const filter = (k: string) => ({
    value: filters[k] || '',
    onChange: (e: { target: { value: string } }) => set({ ...filters, [k]: e.target.value }),
  })
  return (
    <div className="tkl">
      <h1>TKL Log</h1>
      <p>Thank-you letters · Finalized means prepared, with no delivery recorded.</p>
      <section className="panel pad">
        <div className="tkgrid">
          <label>
            Reporting month
            <input type="month" {...filter('month')} />
          </label>
          <label>
            Search letters
            <input type="search" placeholder="Name, case number or staff" {...filter('q')} />
          </label>
          <label>
            Created
            <select {...filter('sort')}>
              <option value="">Newest first</option>
              <option value="old">Oldest first</option>
            </select>
          </label>
          <label>
            Show
            <select {...filter('all')}>
              <option value="">Created or first finalized in month</option>
              <option value="1">All dates</option>
              <option value="outstanding">Outstanding (all dates)</option>
            </select>
          </label>
        </div>
        <Load<Log>
          url={'letters/?' + new URLSearchParams({ ...filters, month: filters.month || month })}
        >
          {(data) => (
            <>
              <div className="tkgrid">
                {Object.entries(data.options).map(([k, v]) => (
                  <label key={k}>
                    {k === 'state' ? 'Status' : k === 'staff' ? 'Staff' : 'Category'}
                    <select {...filter(k)}>
                      <option value="">All</option>
                      {choices(v)}
                    </select>
                  </label>
                ))}
              </div>
              <div className="tkcounts">
                {Object.entries(data.counts).map(([k, v]) => (
                  <div key={k}>
                    <small>{k === 'Outstanding drafts' ? 'Outstanding drafts (month)' : k}</small>
                    <strong>{v}</strong>
                  </div>
                ))}
              </div>
              <small>
                New York time. Monthly review and outstanding draft counts use the creation month.
                Outstanding (all dates) includes every unfinished letter, including those in review.
                Final totals use first finalization. Search and staff, category and status filters apply.
              </small>
              <div className="tkscroll">
                <table>
                  <thead>
                    <tr>
                      {[
                        'Letter',
                        'Case',
                        'Constituent',
                        'Category',
                        'Staff',
                        'Created',
                        'First final',
                        'Status',
                        'Review',
                      ].map((h) => (
                        <th key={h}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.rows.map((r) => (
                      <tr key={r.id}>
                        <td>
                          <a href={'#cases/' + r.case + '/' + r.id}>TKL {r.id}</a>
                        </td>
                        <td>
                          <a href={'#cases/' + r.case}>{r.number}</a>
                        </td>
                        <td>{r.constituent}</td>
                        <td>{r.category}</td>
                        <td>{r.staff}</td>
                        <td>{day(r.created)}</td>
                        <td>{r.finalized ? day(r.finalized) : '—'}</td>
                        <td>{r.state}</td>
                        <td>{r.review}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {!data.rows.length && <p>No letters match these filters.</p>}
            </>
          )}
        </Load>
      </section>
    </div>
  )
}

export function CaseLetters({ id, closed }: { id: string; closed: boolean }) {
  const path = 'letters/case/' + id + '/'
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const selected = Number(location.hash.split('/')[2])
  async function create() {
    setBusy(true)
    try {
      const l = await api<Letter>(path, {})
      location.hash = 'cases/' + id + '/' + l.id
    } catch (e) {
      setError(msg(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <section className="panel pad tkl">
      <div className="bar">
        <h2>Thank-You Letters</h2>
        {!selected && <button disabled={busy} onClick={create}>
          Create letter draft
        </button>}
      </div>
      {error && <p role="alert">{error}</p>}
      <Load<Sources> url={path}>
        {(s) => (
          <>
            {!s.rows.length && (
              <small>No letters yet. Draft at any stage and finalize after closure.</small>
            )}
            {s.rows.map((r) =>
              r.id === selected ? (
                <Load<Letter> key={r.id} url={'letters/' + r.id + '/'}>
                  {(l) => <Editor initial={l} sources={s} closed={closed} />}
                </Load>
              ) : (
                <div key={r.id} className="tkrow">
                  <a href={'#cases/' + id + '/' + r.id}>
                    TKL {r.id} · {r.state} · v{r.version}
                  </a>
                  <span>
                    {r.staff} · Review {r.review}
                  </span>
                  {r.finalized && (
                    <a
                      href={
                        '/api/letters/' +
                        r.id +
                        '/word/' +
                        (r.state === 'Finalized' ? r.version : r.version - 1) +
                        '/'
                      }
                    >
                      Last finalized Word
                    </a>
                  )}
                  <small>
                    Created {stamp(r.created)} · Updated {stamp(r.modified)}
                  </small>
                </div>
              ),
            )}
          </>
        )}
      </Load>
    </section>
  )
}

function Editor({ initial, sources, closed }: { initial: Letter; sources: Sources; closed: boolean }) {
  const [l, set] = useState(initial),
    [c, edit] = useState(initial.content),
    [comment, note] = useState('')
  const [busy, wait] = useState(false),
    [error, fail] = useState(''),
    [notice, tell] = useState('')
  const dirty = JSON.stringify(l.content) !== JSON.stringify(c)
  const [proposing, setProposing] = useState(false)
  const unsaved = dirty || comment.length > 0 || proposing
  useEffect(() => {
    if (!unsaved) return
    const warn = (event: BeforeUnloadEvent) => {
      event.preventDefault()
      event.returnValue = true
    }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [unsaved])
  const final = l.state === 'Finalized',
    locked = final || l.state === 'In review'
  const url = 'letters/' + l.id + '/'
  useEffect(() => {
    document.getElementById('tkeditor')?.scrollIntoView()
  }, [])
  function patch(values: Partial<Content>) {
    edit({
      ...c,
      ...values,
      ...(values.modules || values.issue !== undefined || values.opening !== undefined
        ? { confirmed: false }
        : {}),
    })
    tell('')
  }
  async function act(action: string) {
    if (action === 'Compose' && c.body && !confirm('Replace the edited body with the selected modules?'))
      return
    if (
      action === 'Finalize' &&
      !confirm('Confirm the saved wording and finalize this version? No letter will be sent.')
    )
      return
    if (action === 'Withdraw' && !confirm('Withdraw this review and return to draft?')) return
    wait(true)
    fail('')
    tell('')
    try {
      const payload = { action, serial: l.serial, comment, content: c }
      if (action === 'Compose') {
        const r = await api<{ body: string }>(url, payload)
        patch({ body: r.body, confirmed: false })
        return
      }
      const next = await api<Letter>(url, payload)
      set(next)
      edit(next.content)
      note('')
      tell('Saved · ' + next.state)
    } catch (e) {
      fail(msg(e))
    } finally {
      wait(false)
    }
  }
  function button(action: string, label = action) {
    return (
      <button
        className={action === 'Save' ? 'primary' : ''}
        disabled={busy || proposing || (dirty && !['Save', 'Compose'].includes(action))}
        onClick={() => act(action)}
      >
        {label}
      </button>
    )
  }
  function input(k: keyof Omit<Content, 'confirmed' | 'modules'>, label: string, rows = 0) {
    const props = {
      value: c[k],
      onChange: (e: { target: { value: string } }) =>
        patch({ [k]: e.target.value, ...(['wording', 'body'].includes(k) ? { confirmed: false } : {}) }),
    }
    return (
      <label>
        {label}
        {rows ? (
          <textarea aria-label={label} rows={rows} {...props} />
        ) : (
          <input type={k === 'date' ? 'date' : 'text'} {...props} />
        )}
      </label>
    )
  }
  function move(i: number, d: number) {
    const modules = c.modules.slice()
    modules.splice(i + d, 0, ...modules.splice(i, 1))
    patch({ modules })
  }
  return (
    <div id="tkeditor" data-unsaved={unsaved}>
      <div className="tkrow">
        <strong>
          TKL {l.id} · v{l.version} · {l.state}
        </strong>
        <span>
          {l.staff} · Review {l.review}
        </span>
        <a href={'#cases/' + l.case}>Close builder</a>
      </div>
      <small>
        Created {stamp(l.created)} · Updated {stamp(l.modified)}
      </small>
      {!locked && (
        <fieldset disabled={busy}>
          <h3>Letter details</h3>
          <div className="tkgrid">
            {input('office', 'Fictional letterhead')}
            {input('date', 'Letter date')}
            {input('recipient', 'Recipient')}
            {input('salutation', 'Salutation')}
          </div>
          {input('address', 'Mailing address · this letter only', 2)}
          <div className="tkgrid">
            {input('opening', 'Opening acknowledgment')}
            {input('issue', 'Original issue')}
          </div>
          <h3>Body modules</h3>
          {c.modules.map((m, i) => {
            const update = (v: Partial<typeof m>) =>
              patch({ modules: c.modules.map((x) => (x === m ? { ...x, ...v } : x)) })
            return (
              <div key={m.title} className="tkmodule">
                <label className="check">
                  <input
                    type="checkbox"
                    checked={m.enabled}
                    onChange={() => update({ enabled: !m.enabled })}
                  />
                  {m.title}
                </label>
                <textarea
                  aria-label={m.title + ' text'}
                  rows={2}
                  disabled={!m.enabled}
                  value={m.text}
                  onChange={(e) => update({ text: e.target.value })}
                />
                <div>
                  <button disabled={!i} aria-label={'Move up ' + m.title} onClick={() => move(i, -1)}>
                    ↑
                  </button>
                  <button
                    disabled={i === c.modules.length - 1}
                    aria-label={'Move down ' + m.title}
                    onClick={() => move(i, 1)}
                  >
                    ↓
                  </button>
                </div>
              </div>
            )
          })}
          <p>
            Use Compose from modules to restore the template body at any time. Module edits leave the body intact until you compose again.
          </p>
          {button('Compose', 'Compose from modules')}
          {input('body', 'Letter body', 7)}
          <label>
            Outcome source
            <select
              aria-label="Outcome source"
              value={c.outcome}
              onChange={(e) =>
                patch({
                  outcome: e.target.value,
                  wording: sources.outcomes[e.target.value] || '',
                  confirmed: false,
                })
              }
            >
              <option value="">Choose an outcome</option>
              {choices(Object.keys(sources.outcomes))}
            </select>
          </label>
          {input('wording', 'Outcome wording', 2)}
          <Writing mode={l.writing} url={url} serial={l.serial} content={c}
            onPending={setProposing} onApply={patch} />
          <label className="check">
            <input
              type="checkbox"
              checked={c.confirmed}
              onChange={(e) => patch({ confirmed: e.target.checked })}
            />
            I confirm the letter body and outcome wording.
          </label>
          <div className="tkgrid">
            {input('closing', 'Closing')}
            {input('signature', 'Signature block', 2)}
          </div>
        </fieldset>
      )}
      <article className="tkpaper">
        <small>
          FICTIONAL DEMONSTRATION / {final ? 'FINALIZED' : 'DRAFT'} {dirty ? '· UNSAVED' : ''}
        </small>
        <h3>{c.office}</h3>
        <p>{c.date}</p>
        <p>{[c.recipient, c.address].filter(Boolean).join('\n')}</p>
        {[c.salutation, c.body, c.wording, c.closing, c.signature].map((s, i) => (
          <p key={i}>{s}</p>
        ))}
      </article>
      {l.can_review && l.state === 'In review' && (
        <label>
          Supervisor comment
          <textarea value={comment} onChange={(e) => note(e.target.value)} />
        </label>
      )}
      {!closed && !final && <p>Finalization becomes available after case closure.</p>}
      {l.state === 'Approved' && (
        <p>Editing supersedes approval. Submit again or withdraw review before finalizing.</p>
      )}
      {dirty && <small>Unsaved changes · Save before leaving, exporting or changing status.</small>}
      <div className="actions">
        {!locked && button('Save', 'Save letter')}
        {['Draft', 'Changes requested'].includes(l.state) && button('Submit', 'Submit for review')}
        {l.can_review && l.state === 'In review' && (
          <>
            {button('Approve')}
            {button('Request changes')}
          </>
        )}
        {!final && l.state !== 'Draft' && button('Withdraw', 'Withdraw review')}
        {closed && ['Draft', 'Approved'].includes(l.state) && button('Finalize')}
        {final && button('Correct', 'Create correction')}
        {!dirty && <a href={'/api/' + url + 'word/0/'}>Download {final ? 'final' : 'draft'} Word</a>}
      </div>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      <h3>Letter history</h3>
      {l.history.map((h, i) => (
        <div className="tkrow" key={i}>
          <strong>
            v{h.version} · {h.action}
          </strong>{' '}
          {h.by} · {stamp(h.at)} {h.comment}
          {h.action === 'Finalize' && (
            <a href={'/api/' + url + 'word/' + h.version + '/'}>Final v{h.version} Word</a>
          )}
        </div>
      ))}
    </div>
  )
}
