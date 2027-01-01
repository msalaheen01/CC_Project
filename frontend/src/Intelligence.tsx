import { useEffect, useState } from 'react'
import { api } from './api'
import { label, msg } from './helpers'
import { Breakdown, Findings } from './Findings'
import './intelligence.css'

type Search = Record<string, string>
const filterNames: Search = {
  staff: 'Assigned staff', start: 'Opened from', end: 'Opened through',
  review: 'CARE review due', agency: 'Agency follow-up overdue', unresolved: 'Open or unresolved',
  number: 'Case number', name: 'Constituent name', location: 'Location source',
}
type Hit = {
  id: number
  number: string
  title: string
  description: string
  category: string
  status: string
  opened: string
  closed: string | null
  outcome: string
  location: string
  reasons: string[]
  agency_due: boolean
  review_due: boolean
}
const counters = {
  total: 'Matching cases',
  unresolved: 'Open or unresolved',
  closed: 'Closed',
  resolved: 'Recorded resolved',
  agency: 'Agency follow-up overdue',
  review: 'CARE review due',
}
type Page = {
  token: string
  definitions: string
  groups: Record<string,[string,number][]>
  mode: string
  warning: string
  rows: Hit[]
  staff: Search
  categories: Search
  counts: Record<keyof typeof counters, number>
  page: number
  pages: number
  at: string
}

export default function Intelligence({
  search,
  submit,
}: {
  search: Search
  submit: (s: Search) => void
}) {
  const [question, ask] = useState(search.question ?? '')
  const [clarify, explain] = useState('')
  async function interpret() {
    try {
      const result = await api<{filters:Search}>('intelligence/question/', {question})
      explain('')
      toggle(false)
      run({...result.filters, question, mode:draft.mode ?? ''})
    } catch(e) { explain(msg(e)); toggle(true) }
  }
  const [draft, edit] = useState(search)
  const [expanded, toggle] = useState(
    Boolean(search.query || search.page) && !search.question,
  )
  const [reply, set] = useState<{ request: Search; data?: Page; error?: string }>()
  useEffect(() => {
    const ctrl = new AbortController()
    api<Page>('intelligence/', search, 'POST', ctrl.signal)
      .then((data) => {
        if (!ctrl.signal.aborted) set({ request: search, data })
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) set({ request: search, error: msg(e) })
      })
    return () => ctrl.abort()
  }, [search])
  const current = reply?.request === search ? reply : undefined
  const data = current?.data
  const field = (key: string) => ({
    value: draft[key] ?? '',
    onChange: (e: { target: { value: string } }) => edit({ ...draft, [key]: e.target.value }),
  })
  function run(next: Search) {
    const values = Object.fromEntries(Object.entries(next).filter(([, v]) => v.trim()))
    explain('')
    edit(values)
    submit(values)
  }
  const selected = Object.keys(search).filter((k) => !['page', 'query', 'mode', 'question'].includes(k)).length
  const options = (values: Search = {}) =>
    Object.entries(values).map(([id, name]) => (
      <option key={id} value={id}>
        {name}
      </option>
    ))
  return (
    <div className="discovery">
      <h1>Case Intelligence</h1>
      <form className="panel" onSubmit={e=>{e.preventDefault(); void interpret()}}>
        <label htmlFor="ask">Ask about accessible cases</label>
        <div className="discovery-search">
          <input id="ask" required maxLength={320} value={question} onChange={e=>ask(e.target.value)}
            placeholder="Show unresolved heating complaints from the last three months"/>
          <select aria-label="Search method" {...field('mode')}>
            <option value="">Keyword</option>
            <option value="semantic">Semantic</option>
            <option value="hybrid">Hybrid</option>
          </select>
          <button className="primary">Search</button>
        </div>
        <div className="discovery-tools">
          <button type="button" aria-expanded={expanded} onClick={() => toggle(!expanded)}>
            {expanded ? 'Hide filters' : 'Edit topic and filters'}
            {selected ? ' (' + selected + ')' : ''}
          </button>
          <button type="button" onClick={() => {ask(''); toggle(false); run({})}}>
            Clear search
          </button>
          <small>
            {draft.mode === 'semantic'
              ? 'Similar meaning using a local model'
              : draft.mode === 'hybrid'
                ? 'Keyword and local similarity matches combined'
                : 'Any matching term, strongest matches first'}
          </small>
        </div>
        {clarify && <p role="alert">{clarify} Previous results remain below.</p>}
      </form>
      {expanded && (
      <form
        className="panel"
        onSubmit={(e) => {
          e.preventDefault()
          run({ ...draft, page: '1' })
        }}
      >
        <label htmlFor="discovery-query">Search titles and descriptions</label>
        <div className="discovery-search">
          <input
            id="discovery-query"
            type="search"
            maxLength={160}
            placeholder="Try “broken street lights” or “heating outage”"
            {...field('query')}
          />
          <button type="submit" className="primary">
            Apply filters
          </button>
        </div>
          <div className="discovery-filters">
            <label>
              Constituent name
              <input {...field('name')} />
            </label>
            <label>
              Case number
              <input {...field('number')} />
            </label>
            <label>
              Location source
              <select {...field('location')}>
                <option value="">Issue location (exact)</option>
                <option value="residence">Constituent residence</option>
              </select>
            </label>
            <label>
              Building or address
              <input {...field('address')} />
            </label>
            <label>
              Case status
              <select {...field('status')}>
                <option value="">Any status</option>
                <option value="new">New</option>
                <option value="open">Open</option>
                <option value="closed">Closed</option>
              </select>
            </label>
            <label>
              Category
              <select {...field('category')}>
                <option value="">Any category</option>
                {options(reply?.data?.categories)}
              </select>
            </label>
            <label>
              Assigned staff
              <select {...field('staff')}>
                <option value="">Anyone</option>
                <option value="0">Unassigned</option>
                {options(reply?.data?.staff)}
              </select>
            </label>
            {Object.entries({agency:'Agency follow-up overdue', review:'CARE review due', unresolved:'Open or unresolved'}).map(([k,v])=>
              <label key={k}>{v}<select {...field(k)}><option value="">Any</option><option value="1">Yes</option></select></label>)}
            <label>
              Opened from
              <input type="date" {...field('start')} />
            </label>
            <label>
              Opened through
              <input type="date" {...field('end')} />
            </label>
          </div>
      </form>
      )}
      {!current && <p role="status">Searching visible cases…</p>}
      {current?.error && (
        <p role="alert">
          {current.error} <button onClick={() => submit({ ...search })}>Retry</button>
        </p>
      )}
      {data && (
        <>
          {data.warning && <p role="alert">{data.warning}</p>}
          <div className="discovery-heading">
            <h2>Preliminary search results</h2>
            <div className="discovery-tools">
              <button onClick={() => submit({ ...search })}>Refresh results</button>
              <button onClick={() => document.getElementById('matching-cases')?.focus()}>View cases</button>
            </div>
          </div>
          {search.question && <p>Original question / {search.question}</p>}
          <div className="discovery-line">
            {Object.entries(search).filter(([k])=>!['question','mode','page','query'].includes(k)).map(([k,v])=>
              <span className="discovery-hit" key={k}>
                {k==='address' ? (search.location==='residence'?'Residence':'Issue location') : filterNames[k] ?? label(k)} / {
                  k==='staff' ? (v==='0'?'Unassigned':data.staff[v]??v) :
                  k==='category' ? data.categories[v]??v :
                  ['review','agency','unresolved'].includes(k) ? 'Yes' : v}
              </span>)}
          </div>
          <div className="discovery-heading">
            <strong>
              {search.query
                ? 'Matches for “' + search.query + '”'
                : selected
                  ? 'Filtered cases'
                  : 'All visible cases'}
            </strong>
            <small>
              {search.query ? label(data.mode) + ' search' : 'Structured search'} / As of{' '}
              {new Date(data.at).toLocaleString()}
            </small>
          </div>
          <div className="discovery-counts" aria-live="polite">
            {(Object.keys(counters) as (keyof typeof counters)[]).map((key) => (
              <div key={key}>
                <strong>{data.counts[key]}</strong>
                <span>{counters[key]}</span>
              </div>
            ))}
          </div>
          <small>
            These are preliminary counts of case records. People, households and incidents may appear more than once. Open or unresolved includes
            new, open, partially resolved and unresolved cases. Closure alone does not establish
            resolution.{' '}
            {data.mode !== 'keyword' &&
              'Similarity is a ranking signal, not a probability. Check the underlying records.'}
          </small>
          <Breakdown stats={data}/>
          <details>
            <summary>Staff fact-finding and saved reviews</summary>
            <Findings key={data.token} token={data.token} counters={counters} search={search}/>
          </details>
          <h2 id="matching-cases" tabIndex={-1}>Underlying cases</h2>
          <div className="panel discovery-list">
            {!data.rows.length && (
              <p role="status">No matching cases. Try a shorter phrase or clear a filter.</p>
            )}
            {data.rows.map((r) => (
              <article key={r.id}>
                <div className="discovery-line">
                  <a href={'#cases/' + r.id}>{r.number}</a>
                  <span className={'badge ' + r.status}>{label(r.status)}</span>
                  <span>{r.category}</span><span>{r.location}</span>
                  {r.outcome && <strong>{label(r.outcome)}</strong>}
                  <small>
                    Opened {r.opened}
                    {r.closed ? ' · Closed ' + r.closed : ''}
                  </small>
                </div>
                <h3>
                  <a href={'#cases/' + r.id}>{r.title}</a>
                </h3>
                <p>{r.description}</p>
                <div className="discovery-line">
                  {(r.reasons.length
                    ? r.reasons
                    : [selected ? 'Matches selected filters' : 'Visible case']
                  ).map((reason) => (
                    <span className="discovery-hit" key={reason}>
                      {reason}
                    </span>
                  ))}
                  {r.agency_due && <strong>Agency follow-up overdue</strong>}
                  {r.review_due && <strong>CARE review due</strong>}
                </div>
              </article>
            ))}
          </div>
          {data.pages > 1 && (
            <div className="discovery-tools">
              <button
                disabled={data.page <= 1}
                onClick={() => run({ ...search, page: String(data.page - 1) })}
              >
                Previous
              </button>
              Page {data.page} of {data.pages}
              <button
                disabled={data.page >= data.pages}
                onClick={() => run({ ...search, page: String(data.page + 1) })}
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
