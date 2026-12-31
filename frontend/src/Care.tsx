import { useState } from 'react'
import { api } from './api'
import { Form, Load, Empty } from './ui'
import { label, stamp, msg } from './helpers'
import { instant } from './workflowTypes'
import type { Session } from './types'

interface Clock {
  source: string | null
  baseline: string
  evidence: string
  days: number
  target_days: number
  ratio: number
  due: string
}
interface Risk {
  due: string
  slack: number
  individual_slack: number
  available: number
  risk: boolean
  overdue: boolean
}
interface Item {
  action: string
  service_clock?: Clock
  outreach?: Clock
  key: string
  case: number
  case_number: string
  case_title: string
  task: number | null
  title: string
  reason: string
  concept: string
  version: string
  policy: number
  tier: number
  minutes: number
  clock: Clock
  response?: Clock
  risk: Record<string, Risk>
  coverage: boolean
  blocked: string
  bucket: string
  factors: string[]
  due: string
  acknowledged: boolean
}
interface Totals {
  excluded_shifts: number
  available: number
  remaining: number
  selected: number
  workload: number
  overflow: number
  coverage: number
  reserved: number
  overdue_commitments: number
  reviews_due: number
  updates_due: number
  followups: number
}
interface Plan {
  allowed: boolean
  insights: boolean
  evaluated_at: string
  totals: Totals | null
  items: Item[]
  name: string
  clocks?: {
    review: Clock
    constituent: Clock
    agencies: { dependency: number; description: string; response: Clock; followup: Clock }[]
  }
}
interface Summary {
  name: string
  staff: number | null
  totals: Totals
  urgent: Item[]
}

const reasons: Record<string, string> = {
  DEADLINE_PROTECTION: 'External deadline at risk or past due.',
  COMMITMENT_OVERDUE: 'Staff commitment overdue.',
  COMMITMENT_AT_RISK: 'Staff commitment at risk.',
  PRIORITY_AGING: 'Meaningful review due or approaching.',
  CONSTITUENT_INFORMATION_AGE: 'Constituent update due.',
  AGENCY_FOLLOWUP_DUE: 'Agency outreach due.',
  TASK_AVAILABLE: 'Scheduled follow-up.',
  FOLLOWUP_DUE: 'Follow-up due.',
  UPCOMING_DEADLINE: 'Upcoming external deadline.',
}

function Age({ clock, title }: { clock: Clock; title: string }) {
  return (
    <small>
      <strong>{title}</strong> ·{' '}
      {['commitment', 'follow-up', 'deadline'].includes(clock.evidence) ? 'max(0, 1 + ' : ''}
      {clock.days.toFixed(2)} days / {clock.target_days} days
      {['commitment', 'follow-up', 'deadline'].includes(clock.evidence) ? ')' : ''} ={' '}
      {clock.ratio.toFixed(2)} ·{' '}
      {clock.source
        ? (clock.evidence === 'proxy'
            ? 'Outbound proxy, delivery unverified'
            : label(clock.evidence)) +
          ' ' +
          stamp(clock.source)
        : 'No recorded event · baseline ' + stamp(clock.baseline)}
    </small>
  )
}

function Recommendation({
  item: r,
  insights,
  refresh,
  canDefer,
}: {
  item: Item
  insights: boolean
  refresh: () => void
  canDefer: boolean
}) {
  const [defer, set] = useState(false)
  const [error, fail] = useState('')
  return (
    <article className="entry">
      <div className="bar">
        <strong>{r.title}</strong>
        <span>{r.minutes} min</span>
      </div>
      <a href={'#cases/' + r.case}>
        {r.case_number} · {r.case_title}
      </a>
      <p>
        {reasons[r.reason]} {stamp(r.due)}
      </p>
      {r.risk.hard && (
        <strong className="high">External deadline · {stamp(r.risk.hard.due)}</strong>
      )}
      {r.risk.commitment && (
        <strong>
          {r.risk.commitment.overdue ? 'Overdue staff commitment' : 'Staff commitment'} ·{' '}
          {stamp(r.risk.commitment.due)}
        </strong>
      )}
      {r.factors.includes('AGENCY_RESPONSE_STALE') && <p>Agency information is stale.</p>}
      {r.blocked && <p>{r.blocked}</p>}
      {r.coverage && <p className="high">Escalate for supervisor coverage.</p>}
      {insights && (
        <div className="insight">
          <span className="badge open">CARE · {r.concept}</span> v{r.version} · Policy {r.policy} ·
          Tier {r.tier}
          <Age
            title={
              r.task && !['Priority Aging', 'Age of Information'].includes(r.concept)
                ? 'Days relative to due date, ratio starts at 1 when due'
                : 'Age'
            }
            clock={r.clock}
          />
          {r.response && <Age title="Agency response" clock={r.response} />}
          {r.outreach && r.task && r.reason !== 'AGENCY_FOLLOWUP_DUE' && (
            <Age title="Last agency outreach" clock={r.outreach} />
          )}
          {r.service_clock &&
            r.task &&
            !['Priority Aging', 'Age of Information'].includes(r.concept) && (
              <Age
                title={r.action === 'review' ? 'Review age' : 'Constituent update age'}
                clock={r.service_clock}
              />
            )}
          {Object.entries(r.risk).map(([k, v]) => (
            <small key={k}>
              {label(k)} · {v.available} working minutes before due · {v.individual_slack} min
              individual slack · {v.slack} min workload slack
            </small>
          ))}
          <small>{[r.reason, ...r.factors].map((k) => label(k.toLowerCase())).join(' · ')}</small>
        </div>
      )}
      <div className="actions">
        {r.acknowledged ? (
          <small>Acknowledged · still outstanding</small>
        ) : (
          <button
            onClick={async () => {
              try {
                await api('care/cases/' + r.case + '/acknowledge/', { key: r.key })
                refresh()
              } catch (e) {
                fail(msg(e))
              }
            }}
          >
            Acknowledge
          </button>
        )}
        {r.task && canDefer && <button onClick={() => set(true)}>Defer follow-up</button>}
      </div>
      {error && <p role="alert">{error}</p>}
      {defer && (
        <Form
          submit="Save deferral"
          cancel={() => set(false)}
          save={async (fields) => {
            await api('tasks/' + r.task + '/defer/', {
              reason: fields.reason,
              revised_due: instant(fields.revised_due),
            })
            refresh()
          }}
        >
          <label>
            New follow-up date
            <input required name="revised_due" type="datetime-local" />
          </label>
          <label>
            Deferral reason
            <input required name="reason" />
          </label>
        </Form>
      )}
    </article>
  )
}

const controls: Record<string, string> = {
  high_days: 'High review days',
  medium_days: 'Medium review days',
  low_days: 'Low review days',
  constituent_days: 'Constituent update days',
  response_days: 'Agency response days',
  followup_days: 'Agency outreach days',
  aging_percent: 'Aging reserve (%)',
  review_minutes: 'Review minutes',
  update_minutes: 'Update minutes',
  followup_minutes: 'Follow-up minutes',
}
function Policy({ refresh }: { refresh: () => void }) {
  return (
    <Load<Record<string, number>> url="care/policy/">
      {(p) => (
        <Form
          submit="Publish new version"
          save={async (v) => {
            await api('care/policy/', v)
            refresh()
          }}
        >
          <small>Experimental policy {p.id}. Changes apply to all staff.</small>
          <div className="grid">
            {Object.entries(controls).map(([k, text]) => (
              <label key={k}>
                {text}
                <input
                  name={k}
                  defaultValue={p[k]}
                  type="number"
                  required
                  min={k === 'aging_percent' ? 0 : 1}
                  max={k === 'aging_percent' ? 100 : 3650}
                />
              </label>
            ))}
          </div>
        </Form>
      )}
    </Load>
  )
}

export function Daily({ user }: { user: Session }) {
  const [override, show] = useState<boolean>(),
    [saving, busy] = useState(false)
  const [rev, update] = useState(0),
    [staff, choose] = useState(''),
    [mode, set] = useState('queue')
  const refresh = () => update((v) => v + 1)
  const [error, fail] = useState('')
  return (
    <section className="panel pad care">
      <div className="bar">
        <h2>Daily work queue</h2>
        <div className="actions">
          {user.role !== 'liaison' && (
            <button onClick={() => set(mode === 'team' ? 'queue' : 'team')}>
              {mode === 'team' ? 'Back to queue' : 'Team workload'}
            </button>
          )}
          {user.role === 'administrator' && (
            <button onClick={() => set(mode === 'policy' ? 'queue' : 'policy')}>
              {mode === 'policy' ? 'Back to queue' : 'Scheduling policy'}
            </button>
          )}
          <button onClick={refresh}>Refresh queue</button>
        </div>
      </div>
      {mode === 'policy' ? (
        <Policy
          refresh={() => {
            refresh()
            set('queue')
          }}
        />
      ) : mode === 'team' ? (
        <Load<{ staff: Summary[] }> key={rev} url="care/workload/">
          {(d) =>
            d.staff.map((s) => (
              <div key={s.staff ?? 0} className="entry">
                <div className="bar">
                  <strong>{s.name}</strong>
                  {s.staff && (
                    <button
                      onClick={() => {
                        choose(String(s.staff))
                        set('queue')
                      }}
                    >
                      View queue
                    </button>
                  )}
                </div>
                <small>
                  {s.totals.available} min available · {s.totals.workload} min work ·{' '}
                  {s.totals.overflow} min overflow · {s.totals.coverage} coverage alerts
                </small>
                {s.totals.excluded_shifts > 0 && (
                  <strong role="alert">
                    Invalid shifts excluded: {s.totals.excluded_shifts}. Check the staff schedule.
                  </strong>
                )}
                {s.urgent.map((r) => (
                  <p key={r.key}>
                    <a href={'#cases/' + r.case}>
                      {r.case_number} · {r.title}
                    </a>{' '}
                    · Coverage needed
                  </p>
                ))}
              </div>
            ))
          }
        </Load>
      ) : (
        <Load<Plan> key={rev} url={'care/daily/' + (staff ? '?staff=' + staff : '')}>
          {(d) => (
            <>
              <div className="bar">
                {staff && <button onClick={() => choose('')}>My queue</button>}
                <small>
                  {d.name} · As of {stamp(d.evaluated_at)}
                </small>
                {d.allowed && (
                  <label className="check">
                    <input
                      type="checkbox"
                      disabled={saving}
                      checked={override ?? d.insights}
                      onChange={async (e) => {
                        const value = e.currentTarget.checked
                        busy(true)
                        show(value)
                        fail('')
                        try {
                          await api('care/preferences/', { insights: value }, 'PATCH')
                        } catch (err) {
                          show(!value)
                          fail(msg(err))
                        } finally {
                          busy(false)
                        }
                      }}
                    />
                    Show scheduling insights
                  </label>
                )}
              </div>
              {error && <p role="alert">{error}</p>}
              {d.totals && (
                <>
                  <div className="facts">
                    {[
                      ['Available', d.totals.available],
                      ['Workload', d.totals.workload],
                      ['Remaining', d.totals.remaining],
                      ['Overflow', d.totals.overflow],
                    ].map(([k, v]) => (
                      <div key={k}>
                        <small>{k}</small>
                        <strong>{v} min</strong>
                      </div>
                    ))}
                  </div>
                  <small>
                    {d.totals.excluded_shifts > 0 && (
                      <strong role="alert">
                        Invalid shifts excluded: {d.totals.excluded_shifts}. Ask a manager to check
                        your schedule.{' '}
                      </strong>
                    )}
                    Selected {d.totals.selected} min · {d.totals.coverage} coverage alerts ·
                    Estimates only.{' '}
                    {d.allowed && (override ?? d.insights)
                      ? 'Aging reserve ' + d.totals.reserved + ' min.'
                      : ''}
                  </small>
                  <div className="actions">
                    <span className="badge closed">
                      Overdue commitments {d.totals.overdue_commitments}
                    </span>
                    <span className="badge closed">Reviews due {d.totals.reviews_due}</span>
                    <span className="badge closed">Updates due {d.totals.updates_due}</span>
                    <span className="badge closed">Agency follow-ups {d.totals.followups}</span>
                  </div>
                  {!d.items.length && <Empty>No current recommendations.</Empty>}
                  {['selected', 'overflow', 'blocked'].map((bucket, i) => {
                    const items = d.items.filter((r) => r.bucket === bucket)
                    return items.length ? (
                      <div key={bucket}>
                        <h3>
                          {['Recommended today', 'Beyond capacity', 'Blocked or upcoming'][i]} (
                          {items.length})
                        </h3>
                        {items.map((r) => (
                          <Recommendation
                            key={r.key}
                            item={r}
                            insights={d.allowed && (override ?? d.insights)}
                            refresh={refresh}
                            canDefer={!staff || user.role !== 'liaison'}
                          />
                        ))}
                      </div>
                    ) : null
                  })}
                </>
              )}
            </>
          )}
        </Load>
      )}
    </section>
  )
}

export function CaseInsights({ id }: { id: number }) {
  return (
    <Load<Plan> url={'care/cases/' + id + '/'}>
      {(d) =>
        d.insights && d.clocks ? (
          <section className="panel pad care">
            <h2>CARE · Scheduling insights</h2>
            <Age title="Meaningful review" clock={d.clocks.review} />
            <Age title="Constituent update" clock={d.clocks.constituent} />
            {d.clocks.agencies.map((a) => (
              <div key={a.dependency}>
                <strong>{a.description}</strong>
                <Age
                  title={a.response.ratio >= 1 ? 'Agency response stale' : 'Agency response'}
                  clock={a.response}
                />
                <Age title="Agency follow-up" clock={a.followup} />
              </div>
            ))}
            {d.items.map((r) => (
              <div key={r.key}>
                <strong>{r.title}</strong> · {reasons[r.reason]}{' '}
                {r.coverage ? 'Coverage needed.' : ''}{' '}
                <small>
                  CARE {r.version} · Policy {r.policy} · {r.concept} · Tier {r.tier} · {r.minutes}{' '}
                  min
                </small>
              </div>
            ))}
          </section>
        ) : null
      }
    </Load>
  )
}
