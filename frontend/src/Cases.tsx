import { useState } from 'react'
import { Workflow } from './Workflow'
import { CaseLetters } from './Letters'
import { confirmLetterExit } from './letterNavigation'
import { CaseMessages } from './Messages'
import type { Dependency } from './workflowTypes'
import type { Activity, Case, Context, Event, Ownership, Page, Person, Ref } from './types'
import { Form, Load, Empty, Heading, Pager, Search } from './ui'
import { go, name, label, options, refs, lookup, stamp } from './helpers'
import { api, all } from './api'
import { PersonForm } from './People'

function Picker({ choose }: { choose: (p: Person) => void }) {
  const [search, setSearch] = useState(''),
    [page, setPage] = useState(1),
    [register, set] = useState(false)
  if (register) return <PersonForm done={choose} cancel={() => set(false)} />
  return (
    <>
      <div className="bar">
        <Search
          placeholder="Name, email or phone"
          value={search}
          onSearch={(q) => {
            setSearch(q)
            setPage(1)
          }}
        />
        <button onClick={() => set(true)}>Register new constituent</button>
      </div>
      <Load<Page<Person>>
        url={'constituents/?search=' + encodeURIComponent(search) + '&page=' + page}
      >
        {(data) => (
          <>
            <div className="picker">
              {data.results.map((p) => (
                <button key={p.id} onClick={() => choose(p)}>
                  {name(p)} · #{p.id}
                </button>
              ))}
            </div>
            {!data.count && <Empty>No matching constituents.</Empty>}
            {(data.previous || data.next) && <Pager data={data} page={page} set={setPage} />}
          </>
        )}
      </Load>
    </>
  )
}

function StaffSelect({ staff, current, me }: { staff: Ref[]; current?: number | null; me: number | null }) {
  const [selected, set] = useState('')
  const eligible = staff.filter((r) => r.can_assign && r.id !== current)
  if (!eligible.length) return <p>No eligible staff members are available.</p>
  return (
    <>
      <label>
        Assign to
        <select
          name="staff"
          required={current !== undefined}
          value={selected}
          onChange={(e) => set(e.target.value)}
        >
          <option value="">
            {current === undefined ? 'Leave unassigned' : 'Select staff member'}
          </option>
          {eligible.some((r) => r.id === me) && <option value={String(me)}>Assign to me</option>}
          {refs(eligible.filter((r) => r.id !== me))}
        </select>
      </label>
      {selected && (
        <label>
          Assignment reason
          <input name="reason" required />
        </label>
      )}
    </>
  )
}

function CommunityFields({record}: {record?: Case}) {
  return <>
    <p>Optional community context. Enter only documented relationships.</p>
    <div className="grid">
      <label>Housing development or property group
        <input name="development" maxLength={160} defaultValue={record?.development}/>
      </label>
      <label>Property management organization
        <input name="management" maxLength={160} defaultValue={record?.management}/>
      </label>
      <label>Health or safety concern
        <select name="safety_concern" defaultValue={String(record?.safety_concern ?? false)}>
          <option value="false">None recorded</option>
          <option value="true">Concern reported</option>
        </select>
      </label>
    </div>
  </>
}

export function Intake({ catalog, user }: Context) {
  const [selected, choose] = useState(location.hash.split('/')[2] || '')
  const [links, setLinks] = useState<Record<string, string>>({})
  return (
    <>
      <Heading title="New case" />
      <section className="panel pad">
        <h2>Constituent</h2>
        {selected ? (
          <Load<Person> url={'constituents/' + selected + '/'}>
            {(p) => (
              <div className="row">
                <strong>
                  {name(p)} · #{p.id}
                </strong>
                <button onClick={() => choose('')}>Change</button>
              </div>
            )}
          </Load>
        ) : (
          <Picker choose={(p) => choose(String(p.id))} />
        )}
      </section>
      <Form
        submit="Create case"
        cancel={() => go('cases')}
        save={async (fields) => {
          if (!selected) throw Error('Choose or register a constituent first.')
          const { staff, reason, ...values } = fields
          const created = await api<Case>('cases/', {
            ...values,
            primary_constituent: selected,
            links: Object.entries(links)
              .filter(([, v]) => v)
              .map(([agency, relationship_type]) => ({ agency, relationship_type })),
            assignment: staff ? { staff, reason } : undefined,
          })
          if (user.role === 'liaison' && created.owner && created.owner !== user.staff) go('cases')
          else go('cases/' + created.id)
        }}
      >
        <section className="panel pad">
          <h2>Issue details</h2>
          <label>
            Case title
            <input name="title" required maxLength={200} />
          </label>
          <div className="grid">
            <label>
              Category
              <select name="category" required>
                <option value="">Select category</option>
                {refs(catalog.categories.filter((c) => c.is_active))}
              </select>
            </label>
            <label>
              Priority
              <select name="priority" defaultValue="medium">
                {options(['low', 'medium', 'high'])}
              </select>
            </label>
          </div>
          <label>
            Description
            <textarea name="description" rows={5} required />
          </label>
          <label>
            Issue location (optional)
            <input name="issue_location" />
          </label>
          <CommunityFields/>
        </section>
        <section className="panel pad">
          <h2>Agency involvement</h2>
          {catalog.agencies
            .filter((a) => a.is_active)
            .map((a) => (
              <label className="agency" key={a.id}>
                {a.name}
                <select
                  value={links[a.id] || ''}
                  onChange={(e) => setLinks({ ...links, [a.id]: e.target.value })}
                >
                  <option value="">Not involved</option>
                  {options(['lead', 'supporting', 'referred_to'])}
                </select>
              </label>
            ))}
          {!catalog.agencies.some((a) => a.is_active) && <p>No active agencies.</p>}
        </section>
        {(user.role !== 'liaison' || user.staff !== null) && (
          <section className="panel pad">
            <h2>Ownership</h2>
            <StaffSelect staff={catalog.staff} me={user.staff} />
          </section>
        )}
      </Form>
    </>
  )
}

function History({ id, staff }: { id: string; staff: Ref[] }) {
  const url = 'cases/' + id + '/history/?type='
  return (
    <div className="grid">
      <section className="panel pad">
        <h2>Status history</h2>
        <Load<Event[]> url={url + 'status'} load={all<Event>}>
          {(rows) =>
            rows.map((r) => (
              <div className="entry" key={r.id}>
                <small>{stamp(r.changed_at)}</small>
                <strong>
                  {label(r.to_status)}
                  {r.outcome ? ' · ' + label(r.outcome) : ''}
                </strong>
                <p>{r.reason}</p>
                {r.outcome_evidence_note && <p>Evidence: {r.outcome_evidence_note}</p>}
              </div>
            ))
          }
        </Load>
      </section>
      <section className="panel pad">
        <h2>Ownership history</h2>
        <Load<Ownership[]> url={url + 'ownership'} load={all<Ownership>}>
          {(rows) =>
            rows.length ? (
              rows.map((r) => (
                <div className="entry" key={r.id}>
                  <small>
                    {stamp(r.started_at)} – {r.ended_at ? stamp(r.ended_at) : 'Present'}
                  </small>
                  <strong>{lookup(staff, r.staff)}</strong>
                  <p>{r.reason}</p>
                </div>
              ))
            ) : (
              <Empty>No assignments yet.</Empty>
            )
          }
        </Load>
      </section>
    </div>
  )
}

function Timeline({ id }: { id: string }) {
  const [page, set] = useState(1)
  return (
    <Load<Page<Activity>> url={'cases/' + id + '/history/?type=activities&page=' + page}>
      {(data) =>
        data.count ? (
          <>
            <ol className="timeline">
              {data.results.map((r) => (
                <li key={r.id}>
                  <time>{stamp(r.occurred_at)}</time>
                  <div>
                    <small>
                      {[r.activity_type, r.direction, r.contact_result]
                        .filter(Boolean)
                        .map(label)
                        .join(' · ')}
                    </small>
                    <strong>{r.summary}</strong>
                    {r.detail && <p>{r.detail}</p>}
                    {r.mail && <a href={'#mail/' + r.mail}>View conversation</a>}
                  </div>
                </li>
              ))}
            </ol>
            <Pager data={data} page={page} set={set} />
          </>
        ) : (
          <Empty>No activity recorded yet.</Empty>
        )
      }
    </Load>
  )
}

function ActivityForm({ id, done, cancel }: { id: string; done: () => void; cancel: () => void }) {
  const [evidence, setEvidence] = useState('')
  return (
    <Form
      submit="Save activity"
      cancel={cancel}
      save={async (fields) => {
        if (!confirmLetterExit()) return
        await api('activities/', { ...fields, case: id })
        done()
      }}
    >
      <div className="grid">
        <label>
          Activity type
          <select name="activity_type">
            {options([
              'internal_note',
              'staff_action',
              'agency_update',
              'constituent_update',
              'attempted_contact',
              'received_correspondence',
              'sent_correspondence',
              'other',
            ])}
          </select>
        </label>
        <label>
          Direction<select name="direction">{options(['internal', 'inbound', 'outbound'])}</select>
        </label>
      </div>
      <label>
        Contact result
        <select name="contact_result">
          <option value="">Not applicable</option>
          {options(['reached', 'not_reached'])}
        </select>
      </label>
      <label>
        Communication evidence
        <select name="evidence" value={evidence} onChange={(e) => setEvidence(e.target.value)}>
          <option value="">None</option>
          <option value="confirmed">Constituent received substantive update</option>
          <option value="proxy">Substantive update sent, delivery unverified</option>
          <option value="response">Substantive agency response</option>
          <option value="outreach">Staff contacted agency</option>
        </select>
      </label>
      {evidence && (
        <small>
          {evidence === 'response'
            ? 'Use inbound agency update or received correspondence.'
            : evidence === 'outreach'
              ? 'Use outbound agency update, staff action or sent correspondence.'
              : 'Use outbound constituent update or sent correspondence. Confirmed delivery requires Reached.'}
        </small>
      )}
      {['response', 'outreach'].includes(evidence) && (
        <Load<Dependency[]> url={'dependencies/?case=' + id} load={all<Dependency>}>
          {(rows) => (
            <label>
              Agency dependency
              <select required name="dependency">
                <option value="">Choose outstanding dependency</option>
                {rows
                  .filter((d) => d.party === 'agency' && !d.resolved_at)
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.description} · #{d.id}
                    </option>
                  ))}
              </select>
            </label>
          )}
        </Load>
      )}
      <label>
        Summary
        <input name="summary" maxLength={255} required />
      </label>
      <label>
        Details (optional)
        <textarea name="detail" />
      </label>
    </Form>
  )
}

export function Workspace({ id, user, catalog }: Context & { id: string }) {
  const [action, set] = useState(''),
    [version, update] = useState(0),
    [notice, notify] = useState('')
  const url = 'cases/' + id + '/'
  const cancel = () => set('')
  const done = () => {
    notify(
      action === 'activity'
        ? 'Activity recorded.'
        : action === 'assign'
          ? 'Ownership updated.'
          : 'Case status updated.',
    )
    cancel()
    update(version + 1)
  }
  return (
    <Load<Case> key={version} url={url}>
      {(c) => (
        <>
          <div className="actions">
            <span className="number">{c.case_number}</span>
            <span className={'badge ' + c.status}>{label(c.status)}</span>
            <strong className={c.priority}>{label(c.priority)} priority</strong>
          </div>
          <Heading title={c.title}>
            {catalog.staff.some((r) => r.can_assign && r.id !== c.owner) && (
              <button onClick={() => set('assign')}>{c.owner ? 'Reassign' : 'Assign'}</button>
            )}
            {c.status === 'new' && <button onClick={() => set('open')}>Open case</button>}
            {c.status === 'closed' ? (
              <button onClick={() => set('reopen')}>Reopen case</button>
            ) : (
              <button onClick={() => set('close')}>Close case</button>
            )}
          </Heading>
          {notice && !action && (
            <p className="success" role="status">
              {notice}
            </p>
          )}
          {action && action !== 'activity' && action !== 'context' && (
            <section className="panel pad" key={action}>
              <h2>{label(action)} case</h2>
              <Form
                submit={'Confirm ' + action}
                cancel={cancel}
                save={async (fields) => {
                  if (!confirmLetterExit()) return
                  await api(url + action + '/', fields)
                  if (action === 'assign' && user.role === 'liaison' && Number(fields.staff) !== user.staff) {
                    go('cases')
                    return
                  }
                  done()
                }}
              >
                {action === 'assign' ? (
                  <StaffSelect staff={catalog.staff} current={c.owner} me={user.staff} />
                ) : (
                  <>
                    {action === 'close' && (
                      <>
                        <Load<{ tasks: string[]; agencies: string[] }> url={url + 'outstanding/'}>
                          {({ tasks, agencies }) => <>
                            {tasks.length > 0 && <p role="alert">Complete or cancel open tasks first · {tasks.join(', ')}</p>}
                            {agencies.length > 0 && <label>
                              <input type="checkbox" required name="retain_obligations" value="true" />
                              Keep these agency obligations open after closure · {agencies.join(', ')}
                              <small>Tracked reminders stay in Follow-ups. Closed cases leave CARE.</small>
                            </label>}
                          </>}
                        </Load>
                        <label>
                          Closure outcome
                          <select required name="outcome">
                            <option value="">Select outcome</option>
                            {options([
                              'resolved',
                              'partially_resolved',
                              'referred',
                              'unresolved',
                              'withdrawn',
                            ])}
                          </select>
                        </label>
                        <label>
                          Evidence note (optional)
                          <textarea name="outcome_evidence_note" />
                        </label>
                      </>
                    )}
                    <label>
                      Reason
                      <textarea required name="reason" />
                    </label>
                  </>
                )}
              </Form>
            </section>
          )}
          <section className="panel pad">
            <div className="facts">
              <div>
                <small>Constituent</small>
                <Load<Person> url={'constituents/' + c.primary_constituent + '/'}>
                  {(p) => <a href={'#constituents/' + p.id}>{name(p)}</a>}
                </Load>
              </div>
              <div>
                <small>Assigned to</small>
                {lookup(catalog.staff, c.owner)}
              </div>
              <div>
                <small>Category</small>
                {lookup(catalog.categories, c.category)}
              </div>
              <div>
                <small>Agencies</small>
                {c.agencies.map((a) => lookup(catalog.agencies, a)).join(', ') || 'None'}
              </div>
            </div>
            <h2>Original issue</h2>
            <p>{c.description}</p>
            <small>
              Opened {stamp(c.opened_at)}
              {c.issue_location ? ' · ' + c.issue_location : ''}
            </small>
          </section>
          <section className="panel pad">
            <div className="bar">
              <h2>Community context</h2>
              <button onClick={()=>set('context')}>Edit context</button>
            </div>
            {action === 'context' ? <Form submit="Save context" cancel={cancel} save={async fields=>{
              if (!confirmLetterExit()) return
              await api(url,fields,'PATCH')
              cancel()
              notify('Community context updated.')
              update(version+1)
            }}>
              <label>Issue location<input name="issue_location" defaultValue={c.issue_location} maxLength={255}/></label>
              <CommunityFields record={c}/>
            </Form> : <p>{[c.development, c.management, c.safety_concern && 'Health or safety concern reported']
              .filter(Boolean).join(' / ') || 'No additional context recorded'}</p>}
          </section>
          <CaseLetters id={id} closed={c.status === 'closed'} />
          <Workflow record={c} catalog={catalog} user={user} />
          {user.staff && <CaseMessages id={id} staff={catalog.staff} />}
          <section className="panel pad">
            <div className="bar">
              <h2>Activity timeline</h2>
              <button className="primary" onClick={() => set('activity')}>
                + Add activity
              </button>
            </div>
            {action === 'activity' && <ActivityForm id={id} done={done} cancel={cancel} />}
            <Timeline id={id} />
          </section>
          <History id={id} staff={catalog.staff} />
        </>
      )}
    </Load>
  )
}
