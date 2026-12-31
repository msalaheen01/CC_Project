import { useState } from 'react'
import { download, fmt, displayPolicy, type LabResult, type Values } from './labData'

export interface V3Result extends Pick<
  LabResult,
  'id' | 'config' | 'version' | 'versions' | 'limitations' | 'summary'
> {
  manifest: { inputs: { seed: number; digest: string }[]; source: string; clock: string }
  metric_version: string
  runs: {
    events: { seed: number }
    results: Record<string, { metrics: Values; priorities: Record<string, Values> }>
  }[]
}

const sections: Record<string, Record<string, string>> = {
  'Lifecycle and service': {
    cases: 'Cases',
    active_days: 'Active case-days',
    episodes: 'Episodes',
    resolved: 'Resolved',
    closed: 'Closed',
    active_at_end: 'Active at cutoff',
    pending: 'Pending work',
    unreleased: 'Not yet released',
    future_released: 'Released, due later',
    pending_closure: 'Awaiting closure',
    unresolved: 'Unresolved',
    reopened: 'Reopened',
    closure_days: 'Mean closure lag (days)',
    age: 'Mean information age (days)',
    reviewed_pct: 'Reviewed (%)',
    never: 'Never reviewed',
    max_delay: 'Maximum review delay (days)',
  },
  'Contacts and capacity': {
    attempts: 'Contact attempts',
    confirmed: 'Substantive updates',
    failed: 'Failed attempts',
    non_substantive: 'Reached without update',
    bundles: 'Combined interactions',
    bundle_minutes: 'Combined minutes',
    coverage_minutes: 'Substitute minutes',
    dual_credit: 'Both outcomes recorded',
    coverage_requests: 'Urgent coverage requests',
    covered: 'Covered',
    denied: 'Denied',
    expired: 'Grant expired unused',
    uncovered: 'No substitute',
    available: 'Available minutes',
    used: 'Charged minutes',
    unused: 'Unused minutes',
  },
}
const deadlines = {
  total: 'All generated',
  cancelled: 'Withdrawn before service',
  future: 'Due after horizon',
  due: 'Due',
  on_time: 'On time',
  late: 'Completed late',
  unfinished: 'Unfinished overdue',
  missed_pct: 'Missed (%)',
  completed_late_days: 'Mean completed lateness (days)',
  unfinished_days: 'Mean unfinished age (days)',
  remaining_minutes: 'Overdue minutes remaining',
  recovery_n: 'Misses with full follow-up',
  recovery_pct: 'Recovered in window (%)',
}
const groups = {
  ...sections,
  ...Object.fromEntries(
    ['hard', 'promise', 'ordinary'].map((kind, i) => [
      ['External deadlines', 'Staff commitments', 'Ordinary due dates'][i],
      Object.fromEntries(Object.entries(deadlines).map(([k, v]) => [kind + '_' + k, v])),
    ]),
  ),
} as Record<string, Record<string, string>>
export function SimulationResults({ data }: { data: V3Result }) {
  const [scope, set] = useState(-1)
  const names = Object.keys(data.versions)
  const value = (p: string, k: string) =>
    scope < 0 ? data.summary[p][k].mean : data.runs[scope].results[p].metrics[k]
  const runs = scope < 0 ? data.runs : [data.runs[scope]]
  return (
    <section className="panel pad">
      <div className="bar">
        <h2>
          Simulation {data.version} · Experiment {data.id}
        </h2>
        <span className="badge new">{data.metric_version}</span>
      </div>
      <p>
        {data.config.scenario} · {String(data.config.profile)} · {data.manifest.clock} ·{' '}
        {data.config.days} days · {data.config.designation}
      </p>
      <div className="actions">
        <label>
          Simulation scope
          <select value={scope} onChange={(e) => set(+e.target.value)}>
            <option value="-1">Means across {data.runs.length} seeds</option>
            {data.runs.map((r, i) => (
              <option key={i} value={i}>
                Seed {r.events.seed}
              </option>
            ))}
          </select>
        </label>
        <a href={'/api/lab/' + data.id + '/?export=json'} download>
          JSON · events and results
        </a>
        <a href={'/api/lab/' + data.id + '/?export=csv'} download>
          CSV · metrics
        </a>
        <button
          onClick={() =>
            download(
              'simulation-3-manifest.json',
              JSON.stringify(data.manifest, null, 2),
              'application/json',
            )
          }
        >
          Export manifest
        </button>
      </div>
      <details>
        <summary>Reproduction settings</summary>
        <pre style={{ whiteSpace: 'pre-wrap', overflowWrap: 'anywhere' }}>
          {JSON.stringify(data.manifest, null, 2)}
        </pre>
      </details>
      <p>
        {data.limitations} A dash means no applicable observations. Means exclude unavailable
        values. Unfinished age is a lower bound.
      </p>
      {Object.entries(groups).map(([title, fields], i) => (
        <details key={title} open={i === 0 || i === 2}>
          <summary>{title}</summary>
          <div className="scroll">
            <table aria-label={title}>
              <thead>
                <tr>
                  <th>Metric</th>
                  {names.map((p) => (
                    <th key={p}>{displayPolicy(p)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {Object.entries(fields).map(([k, v]) => (
                  <tr key={k}>
                    <td>{v}</td>
                    {names.map((p) => (
                      <td key={p}>
                        {fmt(value(p, k))}
                        {scope < 0 && data.summary[p][k].n < data.runs.length && (
                          <small>{data.summary[p][k].n} applicable</small>
                        )}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      ))}
      <h3>Review fairness by priority</h3>
      <div className="scroll">
        <table aria-label="Review fairness">
          <thead>
            <tr>
              {[
                'Priority',
                'Policy',
                'Cases',
                'Never reviewed',
                'Reviewed %',
                'Eligible',
                'Eligible reviewed %',
                'P95 delay (days)',
              ].map((h) => (
                <th key={h}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {['high', 'medium', 'low'].flatMap((priority) =>
              names.map((p) => (
                <tr key={p + priority}>
                  <td>{priority}</td>
                  <td>{displayPolicy(p)}</td>
                  {['cases', 'never', 'reviewed_pct', 'eligible', 'eligible_pct', 'delay_p95'].map(
                    (k) => {
                      const numbers = runs
                        .map((r) => r.results[p].priorities[priority][k])
                        .filter((v): v is number => v !== null)
                      return (
                        <td key={k}>
                          {fmt(
                            numbers.length
                              ? numbers.reduce((a, b) => a + b, 0) / numbers.length
                              : null,
                          )}
                        </td>
                      )
                    },
                  )}
                </tr>
              )),
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
