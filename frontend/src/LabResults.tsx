import { useState, useEffect } from 'react'
import { AllocationPanel } from './AllocationPanel'
import { LabChart } from './LabChart'
import {
  average,
  colors,
  contrast,
  download,
  fmt,
  metrics,
  policyName,
  type LabResult,
  type Run,
  type Values,
} from './labData'
import { label } from './helpers'

function CaseTrace({ runs, policies, start }: { runs: Run[]; policies: string[]; start: string }) {
  const [sample, set] = useState(0),
    [index, choose] = useState(0)
  const run = runs[sample]
  const c = run.events.cases[index]
  const date = (i: number) => new Date(Date.parse(start) + i * 86400000).toISOString().slice(0, 10)
  return (
    <section className="panel pad">
      <h2>Case inspector</h2>
      <div className="grid">
        <label>
          Inspection seed
          <select
            value={sample}
            onChange={(e) => {
              set(+e.target.value)
              choose(0)
            }}
          >
            {runs.map((r, i) => (
              <option key={i} value={i}>
                {r.events.seed}
              </option>
            ))}
          </select>
        </label>
        <label>
          Simulated case
          <select value={index} onChange={(e) => choose(+e.target.value)}>
            {run.events.cases.map((x, i) => (
              <option key={x.id} value={i}>
                LAB-{x.id} · {label(x.priority)} · {date(x.opened)}
              </option>
            ))}
          </select>
        </label>
      </div>
      <strong>
        LAB-{c.id} · {label(c.priority)} · Opened {date(c.opened)} · Worker {c.worker + 1}
      </strong>
      {c.tasks.map((t, j) => (
        <small key={j}>
          #{10 * c.id + j} · {t.inquiry ? 'Agency inquiry' : 'Case task'} · {t.minutes} min ·
          released {date(t.release)} · {t.promise ? 'promised' : 'due'} {date(t.due)}{' '}
          {t.hard !== null ? ' · external deadline ' + date(t.hard) : ''}
        </small>
      ))}
      <div className="grid">
        {policies.map((p) => {
          const trace = run.results[p].cases[index]
          return (
            <div key={p} className="entry">
              <strong style={{ color: colors[p] }}>{policyName(p)}</strong>
              <p>
                Max review delay {trace.delay} d · Current gap {trace.current_gap} d · Missed{' '}
                {trace.missed}
              </p>
              <small>
                Outstanding tasks: {trace.pending.join(', ') || 'None'}
                {trace.agency_waiting ? ' · Awaiting agency' : ''}
              </small>
              {trace.history.length ? (
                trace.history.map((h, i) => (
                  <div key={i} className="labEvent">
                    {date(h.day)} · {label(h.action)} {h.task ? '#' + h.task : ''}
                    {h.rank && (
                      <small>
                        Rank {h.rank} · {h.minutes} min · {h.reason}
                      </small>
                    )}
                  </div>
                ))
              ) : (
                <p>No actions recorded</p>
              )}
            </div>
          )
        })}
      </div>
    </section>
  )
}

const trends: Record<string, string> = {
  reviews_over: 'Overdue reviews (cases)',
  age: 'Constituent information age (days)',
  outstanding: 'Outstanding tasks (count)',
  missed: 'Missed deadlines (cumulative count)',
  available: 'Available capacity (min)',
  used: 'Used capacity (min)',
  overdue_high: 'High priority overdue tasks',
  overdue_medium: 'Medium priority overdue tasks',
  overdue_low: 'Low priority overdue tasks',
  scheduling_ms: 'Ranking and allocation (ms)',
  cases: 'Active cases',
  tasks: 'Tasks introduced',
}
const keyMetrics = ['missed_pct', 'max_delay', 'age', 'reviewed_pct', 'completed', 'utilization']
const priorities = ['high', 'medium', 'low']
export function LabResults({ data }: { data: LabResult }) {
  const [compare, pick] = useState('all'),
    [seed, select] = useState(-1),
    [day, move] = useState(0),
    [playing, play] = useState(false)
  const [expand, more] = useState(false)
  const policies = data.config.policies.filter(
    (p) => compare === 'all' || p === 'CARE' || p === compare,
  )
  const runs = seed === -1 ? data.runs : [data.runs[seed]]
  const days = Number(data.config.days)
  const caption =
    data.config.scenario +
    ' · ' +
    (runs.length === 1
      ? 'Single seed ' + runs[0].events.seed
      : 'Mean of ' + runs.length + ' seeds from ' + data.config.seed) +
    ' · ' +
    days +
    ' days'
  useEffect(() => {
    if (!playing) return
    const timer = setInterval(() => move((d) => (d + 1) % days), 850)
    return () => clearInterval(timer)
  }, [playing, days])
  const val = (p: string, k: string) =>
    seed === -1 ? data.summary[p][k].mean : runs[0].results[p].metrics[k]
  const series = (fn: (p: string) => (number | null)[]) =>
    Object.fromEntries(policies.map((p) => [p, fn(p)]))
  const timeline: Record<string, Values[]> = Object.fromEntries(
    policies.map((p) => [
      p,
      runs[0].results[p].timeline.map((_, i) =>
        Object.fromEntries(
          Object.keys(trends).map((k) => [
            k,
            average(runs.map((r) => r.results[p].timeline[i][k])),
          ]),
        ),
      ),
    ]),
  )
  const fairness = (p: string, k: string, priority: string) =>
    average(runs.map((r) => r.results[p].priorities[priority][k]))
  const metadata = JSON.stringify({
    config: data.config,
    versions: data.versions,
    limitations: data.limitations,
    runs: runs.map((r) => ({
      seed: r.events.seed,
      policies: Object.fromEntries(
        policies.map((p) => [
          p,
          { metrics: r.results[p].metrics, changeFromV1: r.results[p].change },
        ]),
      ),
    })),
  })
  const summary = () =>
    download(
      'synthetic-summary.txt',
      [
        'CARE Evaluation Lab · Synthetic simulation',
        caption,
        data.scenario,
        JSON.stringify(data.config),
        JSON.stringify(data.versions),
        'Comparator minus CARE v1, relative to CARE v1. Arrows indicate preferred direction.',
        ...keyMetrics.map(
          (k) =>
            metrics[k] +
            ' / ' +
            policies
              .map(
                (p) =>
                  policyName(p) +
                  ' ' +
                  fmt(val(p, k)) +
                  (p === 'CARE' ? '' : ' / difference ' + contrast(val(p, k), val('CARE', k))),
              )
              .join(' | '),
        ),
        data.limitations,
        metadata,
      ].join('\n'),
    )
  return (
    <>
      <section className="panel pad">
        <div className="bar">
          <h2>Results · Experiment {data.id}</h2>
          <span className="badge open">Synthetic simulation</span>
        </div>
        <strong>{caption}</strong>
        <small>
          {data.scenario} · Engine {data.version} ·{' '}
          {policies.map((p) => policyName(p) + ' ' + data.versions[p]).join(' · ')}
        </small>
        <details>
          <summary>Recorded configuration</summary>
          <p>
            {Object.entries(data.config)
              .map(([k, v]) => label(k) + ' ' + v)
              .join(' · ')}
          </p>
          <small>
            {Object.entries(data.parameters)
              .map(([k, v]) => label(k) + ' ' + v)
              .join(' · ')}
          </small>
        </details>
        <div className="grid">
          <label>
            Comparison
            <select value={compare} onChange={(e) => pick(e.target.value)}>
              <option value="all">All policies</option>
              {data.config.policies
                .filter((p) => p !== 'CARE')
                .map((p) => (
                  <option key={p} value={p}>
                    CARE v1 vs {policyName(p)}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Result scope
            <select value={seed} onChange={(e) => select(+e.target.value)}>
              <option value="-1">All recorded seeds</option>
              {data.runs.map((r, i) => (
                <option value={i} key={i}>
                  Seed {r.events.seed}
                </option>
              ))}
            </select>
          </label>
        </div>
        <div className="actions">
          <a href={'/api/lab/' + data.id + '/?export=csv'} download>
            CSV · all runs
          </a>
          <a href={'/api/lab/' + data.id + '/?export=json'} download>
            JSON · full data
          </a>
          <button onClick={summary}>Export summary</button>
        </div>
        <small>
          ↑ Higher preferred · ↓ Lower preferred · Dot indicates context only. Differences are
          comparator minus CARE v1, relative to CARE v1.{' '}
          {runs.length > 1 ? 'Mean ± population SD.' : ''} A dash indicates no applicable
          denominator.
        </small>
        <div className="scroll">
          <table aria-label="Policy results">
            <thead>
              <tr>
                <th>Metric</th>
                {policies.map((p) => (
                  <th key={p} style={{ color: colors[p] }}>
                    {policyName(p)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(expand ? Object.keys(metrics) : keyMetrics).map((k) => (
                <tr key={k}>
                  <td>{metrics[k]}</td>
                  {policies.map((p) => (
                    <td key={p}>
                      <strong>{fmt(val(p, k))}</strong>
                      {runs.length > 1 && val(p, k) !== null && ' ± ' + fmt(data.summary[p][k].sd)}
                      {runs.length > 1 && data.summary[p][k].n < runs.length && (
                        <small>
                          {data.summary[p][k].n} of {runs.length} seeds applicable
                        </small>
                      )}
                      {p !== 'CARE' && <small>Δ {contrast(val(p, k), val('CARE', k))}</small>}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <button onClick={() => more(!expand)}>
          {expand ? 'Show key metrics' : 'Show all metrics'}
        </button>
        <small>{data.limitations}</small>
      </section>
      <section className="panel pad">
        <h2>Recorded timeline</h2>
        <div className="actions">
          <button onClick={() => play(!playing)}>{playing ? 'Pause' : 'Play'}</button>
          <button disabled={day === 0} onClick={() => move(day - 1)}>
            Previous day
          </button>
          <strong>
            Day {day + 1} of {days}
          </strong>
          <button disabled={day === days - 1} onClick={() => move(day + 1)}>
            Next day
          </button>
        </div>
        <input
          type="range"
          aria-label="Simulated day"
          min={1}
          max={days}
          value={day + 1}
          onChange={(e) => move(+e.target.value - 1)}
        />
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Day {day + 1}</th>
                {policies.map((p) => (
                  <th key={p} style={{ color: colors[p] }}>
                    {policyName(p)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(trends).map(([k, text]) => (
                <tr key={k}>
                  <td>{text}</td>
                  {policies.map((p) => (
                    <td key={p}>{fmt(timeline[p][day][k])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="grid">
          {['reviews_over', 'age', 'outstanding', 'missed'].map((k) => (
            <LabChart
              key={k}
              title={trends[k]}
              caption={caption}
              metadata={metadata}
              day={day}
              series={series((p) => timeline[p].map((t) => t[k]))}
            />
          ))}
        </div>
      </section>
      <section className="panel pad">
        <h2>Capacity and fairness</h2>
        <div className="grid">
          {['max_delay', 'completed', 'utilization'].map((k) => (
            <LabChart
              key={k}
              title={metrics[k].slice(0, -2)}
              caption={caption}
              metadata={metadata}
              labels={['Full horizon']}
              series={series((p) => [val(p, k)])}
            />
          ))}
          <LabChart
            title="Cases reviewed (%) by priority"
            labels={priorities.map(label)}
            caption={caption}
            metadata={metadata}
            series={series((p) =>
              priorities.map((priority) => fairness(p, 'reviewed_pct', priority)),
            )}
          />
        </div>
        <details>
          <summary>Review gaps and delays by priority</summary>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Priority</th>
                  <th>Policy</th>
                  <th>Mean d</th>
                  <th>Median d</th>
                  <th>P95 d</th>
                  <th>Max delay d</th>
                  <th>Ever over %</th>
                </tr>
              </thead>
              <tbody>
                {priorities.flatMap((priority) =>
                  policies.map((p) => (
                    <tr key={priority + p}>
                      <td>{label(priority)}</td>
                      <td>{policyName(p)}</td>
                      {[
                        'review_mean',
                        'review_median',
                        'review_p95',
                        'max_delay',
                        'exceeded_pct',
                      ].map((k) => (
                        <td key={k}>{fmt(fairness(p, k, priority))}</td>
                      ))}
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        </details>
        <details>
          <summary>Workload by staff member</summary>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Worker</th>
                  <th>Policy</th>
                  <th>Available min</th>
                  <th>Used min</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {runs[0].results.CARE.staff.map((_, i) =>
                  policies.map((p) => (
                    <tr key={p + i}>
                      <td>{i + 1}</td>
                      <td>{policyName(p)}</td>
                      {['available', 'used', 'actions'].map((k) => (
                        <td key={k}>{fmt(average(runs.map((r) => r.results[p].staff[i][k])))}</td>
                      ))}
                    </tr>
                  )),
                )}
              </tbody>
            </table>
          </div>
        </details>
      </section>
      {runs[0].results.CARE.allocation && (
        <AllocationPanel run={runs[0]} day={day} policies={policies} metadata={metadata} />
      )}
      <CaseTrace runs={data.runs} policies={policies} start={data.start} />
    </>
  )
}
