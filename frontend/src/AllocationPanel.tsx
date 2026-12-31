import { useRef, useState } from 'react'
import { download, policyName, type Run } from './labData'

const keys = ['hard', 'commitment', 'review', 'update', 'followup', 'other', 'unused'] as const
const palette = ['#87374b', '#b56729', '#21645a', '#395eab', '#79529c', '#667785', '#d6dfe5']
export function AllocationPanel({
  run,
  policies,
  day,
  metadata,
}: {
  run: Run
  policies: string[]
  day: number
  metadata: string
}) {
  const [worker, set] = useState(0)
  const ref = useRef<SVGSVGElement>(null)
  const days = policies.map((p) =>
    run.results[p].allocation!.find((d) => d.worker === worker && d.day === day)!,
  )
  const height = 95 + policies.length * 32
  return (
    <section className="panel pad">
      <h2>Staff capacity and review delays</h2>
      <p>Use timeline controls to change day. Mean view shows the first seed here.</p>
      <label>
        Allocation worker
        <select value={worker} onChange={(e) => set(Number(e.target.value))}>
          {run.results.CARE.staff.map((_, i) => (
            <option key={i} value={i}>
              Worker {i + 1}
            </option>
          ))}
        </select>
      </label>
      <svg
        ref={ref}
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-label="Staff minutes"
        viewBox={'0 0 820 ' + height}
        style={{ width: '100%', maxWidth: 1000 }}
        fontSize="13"
        fontFamily="Segoe UI"
        fill="#243f50"
      >
        <metadata>{metadata}</metadata>
        <rect width="820" height={height} fill="white" />
        <text x="10" y="21">
          Synthetic · Seed {run.events.seed} · Day {day + 1} · Worker {worker + 1} · Minutes of{' '}
          {days[0].available}
        </text>
        {keys.map((k, i) => (
          <g key={k}>
            <rect x={10 + i * 115} y="36" width="10" height="10" fill={palette[i]} />
            <text x={25 + i * 115} y="46">
              {k}
            </text>
          </g>
        ))}
        {days.map((d, j) => (
          <g key={j} transform={'translate(10 ' + (62 + j * 32) + ')'}>
            <text y="16">{policyName(policies[j])}</text>
            {!d.available ? (
              <text x="115" y="16">
                Off shift
              </text>
            ) : (
              keys.map((k, i) => {
                const x = 115 + (675 * keys.slice(0, i).reduce((s, v) => s + d[v], 0)) / d.available
                const width = (675 * d[k]) / d.available
                return (
                  <g key={k}>
                    <title>
                      {k} · {d[k]} min
                    </title>
                    <rect x={x} width={width} height="23" fill={palette[i]} />
                    {width > 28 && (
                      <text
                        x={x + width / 2}
                        y="16"
                        textAnchor="middle"
                        fill={k === 'unused' ? '#243f50' : 'white'}
                      >
                        {d[k]}
                      </text>
                    )}
                  </g>
                )
              })
            )}
          </g>
        ))}
      </svg>
      <button
        onClick={() =>
          download(
            'synthetic-capacity.svg',
            new XMLSerializer().serializeToString(ref.current!),
            'image/svg+xml',
          )
        }
      >
        Export capacity SVG
      </button>
      <h3>All workers · Full run</h3>
      <p>
        Counts by maximum review delay in days. Reserve use shows shifts with less than one action
        left after protected service, out of shifts with a positive reserve.
      </p>
      <div style={{ overflowX: 'auto' }}>
        <table>
          <thead>
            <tr>
              {[
                'Policy',
                '0',
                '1–7',
                '8–14',
                '15+',
                'Never reviewed',
                'Review reserve used',
                'Update reserve used',
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {policies.map((p) => {
              const { cases, metrics: m } = run.results[p]
              return (
                <tr key={p}>
                  <td>{policyName(p)}</td>
                  {[0, 7, 14, Infinity].map((v, i) => (
                    <td key={i}>
                      {cases.filter((c) => c.delay <= v && c.delay > [-1, 0, 7, 14][i]).length}
                    </td>
                  ))}
                  <td>
                    {cases.filter((c) => !c.history.some((h) => h.action === 'review')).length}
                  </td>
                  <td>
                    {m.reserved_spent} / {m.reserved_days}
                  </td>
                  <td>
                    {m.communication_spent} / {m.communication_days}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {policies.map((p, i) => {
        const d = days[i],
          result = run.results[p]
        const skips: Record<string, Record<string, number>> = {}
        for (const a of result.allocation!)
          for (const [id, reason] of Object.entries(a.skipped)) {
            const counts = (skips[id] ??= {})
            counts[reason] = (counts[reason] ?? 0) + 1
          }
        return (
          <details key={p}>
            <summary>
              {policyName(p)} · {d.escalations.length} deadline escalations · {d.warnings.length}{' '}
              coverage warnings today
            </summary>
            <p>
              Selected shift exclusions {JSON.stringify(d.excluded)}.{' '}
              {d.exceptions
                .map(
                  (x) =>
                    x.reason + ' · task ' + x.task + ' displaced LAB-' + x.case + ' ' + x.action,
                )
                .join(', ')}
            </p>
            <p>
              Never reviewed across all workers, with daily exclusion counts. Recent arrivals may
              have no review due.
            </p>
            <div style={{ maxHeight: 250, overflow: 'auto' }}>
              {result.cases
                .filter((c) => !c.history.some((h) => h.action === 'review'))
                .map((c) => (
                  <div key={c.id}>
                    LAB-{c.id} ·{' '}
                    {Object.entries(skips[c.id] ?? {})
                      .map(([k, v]) => k + ' ' + v)
                      .join(', ') || 'No review generated'}
                  </div>
                ))}
            </div>
          </details>
        )
      })}
    </section>
  )
}
