import { useState } from 'react'
import { Daily } from './Care'
import type { Case, Context, Page, Person, Catalog } from './types'
import { Load, Empty, Heading, Pager, Search } from './ui'
import { date, label, lookup, name, options, refs } from './helpers'

export function CaseTable({ query, catalog }: { query: string; catalog: Catalog }) {
  const [page, set] = useState(1)
  return (
    <Load<Page<Case>> url={'cases/?' + query + '&page=' + page}>
      {(data) =>
        data.count ? (
          <>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Case number</th>
                    <th>Title</th>
                    <th>Status</th>
                    <th>Priority</th>
                    <th>Assigned to</th>
                    <th>Opened</th>
                  </tr>
                </thead>
                <tbody>
                  {data.results.map((c) => (
                    <tr key={c.id}>
                      <td>
                        <a className="number" href={'#cases/' + c.id}>
                          {c.case_number}
                        </a>
                      </td>
                      <td>
                        <a className="title" href={'#cases/' + c.id}>
                          {c.title}
                        </a>
                      </td>
                      <td>
                        <span className={'badge ' + c.status}>{label(c.status)}</span>
                      </td>
                      <td className={c.priority}>{label(c.priority)}</td>
                      <td>{lookup(catalog.staff, c.owner)}</td>
                      <td>{date(c.opened_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pager data={data} page={page} set={set} />
          </>
        ) : (
          <Empty>No cases found.</Empty>
        )
      }
    </Load>
  )
}

export function Directory({ user, catalog, dashboard }: Context & { dashboard: boolean }) {
  const team = location.hash.startsWith('#cases/team') && user.role !== 'liaison'
  const initial = team ? location.hash.split('/')[2] : ''
  const [filters, set] = useState<Record<string, string>>(initial ? { staff: initial } : {})
  const query = new URLSearchParams()
  Object.entries(filters).forEach(([k, v]) => {
    if (v) query.set(k, v)
  })
  if (dashboard) query.set('staff', String(user.staff))
  const select = (key: string) => ({
    value: filters[key] || '',
    onChange: (e: React.ChangeEvent<HTMLSelectElement>) =>
      set({ ...filters, [key]: e.target.value }),
  })
  const metrics = [
    ['Open', 'status', 'open'],
    ['New', 'status', 'new'],
    ['Closed', 'status', 'closed'],
    ['High priority', 'priority', 'high'],
  ]
  return (
    <>
      <Heading title={dashboard ? 'My dashboard' : team ? 'Team assignments' : 'Case directory'}>
        <a className="primary" href="#cases/new">
          + New case
        </a>
      </Heading>
      {dashboard && user.staff && <Load<{ pending: number; outside: number; working: boolean }> url="messages/summary/">
        {(s) => s.pending ? <div className="panel pad bar">
          <strong>{s.working && s.outside ? 'Start of shift · ' : ''}{s.pending} awaiting acknowledgment
            {s.outside > 0 && ' · ' + s.outside + ' received outside working hours'}</strong>
          <a href="#messages/assignments">Review assignments</a>
        </div> : null}
      </Load>}
      {dashboard && <Daily user={user} />}
      {dashboard && !user.staff ? (
        <Empty>
          Your account has no staff profile. Ask an administrator to link one for assignment counts.{' '}
          <a href="#cases">Browse accessible cases</a>
        </Empty>
      ) : (
        <>
          {dashboard && (
            <div className="metrics">
              {metrics.map(([title, k, v]) => (
                <button
                  className={v}
                  key={v}
                  aria-pressed={filters[k] === v}
                  onClick={() => set(filters[k] === v ? {} : { [k]: v })}
                >
                  <span>{title}</span>
                  <Load<Page<Case>> url={'cases/?staff=' + user.staff + '&' + k + '=' + v}>
                    {(data) => <strong>{data.count}</strong>}
                  </Load>
                </button>
              ))}
            </div>
          )}
          <section className="panel">
            <div className="bar">
              {dashboard && <h2>Assigned to me</h2>}
              <Search
                placeholder="Case number or title"
                value={filters.search || ''}
                onSearch={(search) => set({ ...filters, search })}
              />
              <select aria-label="Sort cases" {...select('ordering')}>
                <option value="">Newest first</option>
                <option value="opened_at">Oldest first</option>
                <option value="title">Title A–Z</option>
                <option value="case_number">Case number</option>
                <option value="-updated_at">Recently updated</option>
              </select>
            </div>
            {!dashboard && (
              <div className="filters">
                <label>
                  Status
                  <select {...select('status')}>
                    <option value="">All statuses</option>
                    {options(['new', 'open', 'closed'])}
                  </select>
                </label>
                <label>
                  Priority
                  <select {...select('priority')}>
                    <option value="">All priorities</option>
                    {options(['low', 'medium', 'high'])}
                  </select>
                </label>
                <label>
                  Category
                  <select {...select('category')}>
                    <option value="">All categories</option>
                    {refs(catalog.categories)}
                  </select>
                </label>
                <label>
                  Agency
                  <select {...select('agency')}>
                    <option value="">All agencies</option>
                    {refs(catalog.agencies)}
                  </select>
                </label>
                <label>
                  Assigned staff
                  <select {...select('staff')}>
                    <option value="">All staff</option>
                    {initial && !catalog.staff.some((r) => String(r.id) === initial) && (
                      <option value={initial}>Inactive #{initial}</option>
                    )}
                    {refs(catalog.staff)}
                  </select>
                </label>
                <button onClick={() => set({})}>Reset</button>
              </div>
            )}
            {team && <p>Select a case to assign it or transfer ownership.</p>}
            <CaseTable key={query.toString()} query={query.toString()} catalog={catalog} />
          </section>
        </>
      )}
    </>
  )
}

export function People() {
  const [q, search] = useState(''),
    [page, set] = useState(1)
  return (
    <>
      <Heading title="Constituent directory">
        <a className="primary" href="#constituents/new">
          + Register constituent
        </a>
      </Heading>
      <section className="panel">
        <div className="bar">
          <Search
            placeholder="Name, email or phone"
            value={q}
            onSearch={(v) => {
              search(v)
              set(1)
            }}
          />
        </div>
        <Load<Page<Person>> url={'constituents/?search=' + encodeURIComponent(q) + '&page=' + page}>
          {(data) =>
            data.count ? (
              <>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Name</th>
                        <th>Preferred name</th>
                        <th>Language</th>
                        <th>Record</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.results.map((p) => (
                        <tr key={p.id}>
                          <td>
                            <a href={'#constituents/' + p.id}>{name(p)}</a>
                          </td>
                          <td>{p.preferred_name || '—'}</td>
                          <td>{p.preferred_language}</td>
                          <td>#{p.id}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pager data={data} page={page} set={set} />
              </>
            ) : (
              <Empty>No constituents found.</Empty>
            )
          }
        </Load>
      </section>
    </>
  )
}
