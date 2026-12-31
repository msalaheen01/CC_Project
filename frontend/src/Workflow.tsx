import { useState } from 'react'
import { CaseInsights } from './Care'
import { api, all } from './api'
import { label, lookup, options, refs, stamp } from './helpers'
import { Empty, Form, Load } from './ui'
import { TaskPanel, NewTask } from './Tasks'
import type { Case, Context } from './types'
import type { Dependency, Flag, Review } from './workflowTypes'

const titles = { tasks: 'Task', dependencies: 'Dependency', reviews: 'Review', flags: 'Flag' }
type Section = keyof typeof titles
export function Workflow({ record, user, catalog }: Context & { record: Case }) {
  const [section, choose] = useState<Section>('tasks')
  const [version, refresh] = useState(0),
    [adding, set] = useState(false),
    [party, select] = useState('agency')
  const done = () => {
    refresh(version + 1)
    set(false)
    select('agency')
  }
  const path = (key: Section) => key + '/?case=' + record.id
  const create = async (v: Record<string, string>) => {
    await api(section + '/', { ...v, case: record.id })
    done()
  }
  return (
    <section className="panel pad workflow">
      <CaseInsights key={'care-' + version} id={record.id} />
      {section !== 'flags' && (
        <Load<Flag[]> key={'flags-' + version} url={path('flags')} load={all<Flag>}>
          {(rows) =>
            rows
              .filter((f) => !f.removed_at)
              .map((f) => (
                <strong key={f.id} className="high">
                  {f.flag_type === 'cm_referral' ? 'CM referral' : 'CM monitoring'} · {f.reason}
                </strong>
              ))
          }
        </Load>
      )}
      <div className="bar">
        <div className="actions">
          {(Object.keys(titles) as Section[]).map((k) => (
            <button
              key={k}
              aria-pressed={k === section}
              onClick={() => {
                choose(k)
                set(false)
                select('agency')
              }}
            >
              {k === 'flags' ? 'CM flags' : label(k)}
            </button>
          ))}
        </div>
        {!(record.status === 'closed' && ['tasks', 'dependencies'].includes(section)) && (
          <button className="primary" onClick={() => set(!adding)}>
            {adding ? 'Dismiss' : '+ ' + titles[section]}
          </button>
        )}
      </div>
      {!user.staff && (
        <small>
          A staff profile is required to complete or defer tasks, review cases and change flags.
        </small>
      )}
      <Load<Dependency[]> key={version} url={path('dependencies')} load={all<Dependency>}>
        {(deps) => {
          const props = { record, user, catalog, done, dependencies: deps }
          return (
            <>
              {section === 'tasks' && (
                <>
                  {adding && <NewTask {...props} />}
                  <TaskPanel {...props} />
                </>
              )}
              {section === 'dependencies' && (
                <>
                  {adding && (
                    <Form submit="Add dependency" save={create}>
                      <label>
                        Waiting for
                        <select name="party" value={party} onChange={(e) => select(e.target.value)}>
                          {options(['agency', 'constituent', 'staff', 'third_party'])}
                        </select>
                      </label>
                      {party === 'agency' && (
                        <label>
                          Linked agency
                          <select name="agency" required>
                            <option value="">Choose agency</option>
                            {refs(catalog.agencies.filter((a) => record.agencies.includes(a.id)))}
                          </select>
                        </label>
                      )}
                      <label>
                        Required response or action
                        <textarea required name="description" />
                      </label>
                    </Form>
                  )}
                  {!deps.length && <Empty>No dependencies recorded.</Empty>}
                  {deps.map((d) => (
                    <article className="entry" key={d.id}>
                      <small>
                        {stamp(d.created_at)} · {d.resolved_at ? 'Resolved' : 'Waiting'} ·{' '}
                        {d.agency ? lookup(catalog.agencies, d.agency) : label(d.party)}
                      </small>
                      <strong>{d.description}</strong>
                      {d.resolved_at ? (
                        <p>
                          {stamp(d.resolved_at)} · {d.resolution_notes}
                        </p>
                      ) : d.followup ? (
                        <a href={'#follow-ups/' + d.followup}>Manage inquiry in Follow-ups</a>
                      ) : (
                        <Form
                          submit="Resolve dependency"
                          save={async (v) => {
                            await api('dependencies/' + d.id + '/resolve/', v)
                            done()
                          }}
                        >
                          <label>
                            Resolution notes
                            <input required name="resolution_notes" />
                          </label>
                        </Form>
                      )}
                    </article>
                  ))}
                </>
              )}
              {section === 'reviews' && (
                <>
                  {adding && (
                    <Form submit="Record review" save={create}>
                      <label>
                        Assessment
                        <textarea required name="assessment" />
                      </label>
                      <label>
                        Recommended next action
                        <textarea required name="next_action" />
                      </label>
                    </Form>
                  )}
                  <Load<Review[]> url={path('reviews')} load={all<Review>}>
                    {(rows) =>
                      rows.length ? (
                        rows.map((r) => (
                          <article className="entry" key={r.id}>
                            <small>
                              {stamp(r.reviewed_at)} · {lookup(catalog.staff, r.reviewer)}
                            </small>
                            <p>{r.assessment}</p>
                            <strong>Next action</strong>
                            <p>{r.next_action}</p>
                          </article>
                        ))
                      ) : (
                        <Empty>No meaningful reviews recorded.</Empty>
                      )
                    }
                  </Load>
                </>
              )}
              {section === 'flags' && (
                <>
                  {adding && (
                    <Form submit="Apply flag" save={create}>
                      <label>
                        Flag type
                        <select name="flag_type">
                          <option value="cm_referral">CM referral</option>
                          <option value="cm_monitoring">CM monitoring</option>
                        </select>
                      </label>
                      <label>
                        Flag reason
                        <input required name="reason" />
                      </label>
                    </Form>
                  )}
                  <Load<Flag[]> url={path('flags')} load={all<Flag>}>
                    {(rows) =>
                      rows.length ? (
                        rows.map((f) => (
                          <article className="entry" key={f.id}>
                            <strong>
                              {f.flag_type === 'cm_referral' ? 'CM referral' : 'CM monitoring'} ·{' '}
                              {f.removed_at ? 'Removed' : 'Active'}
                            </strong>
                            <p>{f.reason}</p>
                            <small>
                              Applied by {lookup(catalog.staff, f.applied_by)} ·{' '}
                              {stamp(f.applied_at)}
                            </small>
                            {f.removed_at ? (
                              <>
                                <p>{f.removal_reason}</p>
                                <small>
                                  Removed by {lookup(catalog.staff, f.removed_by)} ·{' '}
                                  {stamp(f.removed_at)}
                                </small>
                              </>
                            ) : (
                              <Form
                                submit="Remove flag"
                                save={async (v) => {
                                  await api('flags/' + f.id + '/remove/', v)
                                  done()
                                }}
                              >
                                <label>
                                  Removal reason
                                  <input required name="reason" />
                                </label>
                              </Form>
                            )}
                          </article>
                        ))
                      ) : (
                        <Empty>No Council Member flags.</Empty>
                      )
                    }
                  </Load>
                </>
              )}
            </>
          )
        }}
      </Load>
    </section>
  )
}
