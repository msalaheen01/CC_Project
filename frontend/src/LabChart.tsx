import { useRef } from 'react'
import { colors, policyName, fmt, download } from './labData'

interface Props {
  title: string
  series: Record<string, (number | null)[]>
  metadata: string
  caption: string
  day?: number
  labels?: string[]
}
export function LabChart({ title, series, caption, metadata, day, labels }: Props) {
  const ref = useRef<SVGSVGElement>(null)
  const keys = Object.keys(series)
  const n = series[keys[0]].length
  const max = Math.max(
    1,
    ...Object.values(series)
      .flat()
      .map((v) => v ?? 0),
  )
  const x = (i: number) => 52 + (462 * i) / Math.max(1, n - 1)
  const y = (v: number) => 210 - (125 * v) / max
  const width = 462 / n
  return (
    <div className="labChart">
      <svg
        ref={ref}
        role="img"
        aria-label={title}
        viewBox="0 0 540 260"
        width="540"
        height="260"
        xmlns="http://www.w3.org/2000/svg"
        fontFamily="Segoe UI, sans-serif"
        fontSize="12"
        fill="#253f53"
      >
        <metadata>{metadata}</metadata>
        <rect width="540" height="260" fill="white" />
        <text x="12" y="22" fontSize="16" fontWeight="bold">
          {title}
        </text>
        <text x="12" y="41">
          Synthetic · {caption}
        </text>
        {keys.map((p, i) => (
          <text
            key={p}
            x={14 + (i % 4) * 126}
            y={58 + Math.floor(i / 4) * 15}
            fontWeight="bold"
            fill={colors[p]}
          >
            ● {policyName(p)}
          </text>
        ))}
        {[0, 0.5, 1].map((f) => (
          <g key={f}>
            <path stroke="#d8e4eb" d={'M52 ' + y(f * max) + 'H514'} />
            <text x="46" textAnchor="end" y={y(f * max) + 4}>
              {fmt(max * f)}
            </text>
          </g>
        ))}
        {day !== undefined && (
          <line x1={x(day)} x2={x(day)} y1="79" y2="219" stroke="#526878" strokeDasharray="3 3" />
        )}
        {keys.map((p, j) => (
          <g key={p} fill={colors[p]}>
            {!labels && (
              <polyline
                points={series[p].map((v, i) => x(i) + ',' + y(v ?? 0)).join(' ')}
                fill="none"
                stroke={colors[p]}
                strokeWidth="2.3"
              />
            )}
            {series[p].map((v, i) => {
              const tip = (
                <title>
                  {policyName(p)} · {labels?.[i] || 'Day ' + (i + 1)} · {title} · {fmt(v)}
                </title>
              )
              if (labels) {
                const w = Math.min(85, (width * 0.8) / keys.length)
                const center = 52 + width * (i + 0.5) + w * (j - (keys.length - 1) / 2)
                return (
                  <g key={i}>
                    <rect
                      x={center - w * 0.43}
                      y={y(v ?? 0)}
                      width={w * 0.86}
                      height={210 - y(v ?? 0)}
                    >
                      {tip}
                    </rect>
                    <text
                      visibility={w < 34 ? 'hidden' : 'visible'}
                      x={center}
                      y={y(v ?? 0) - 4}
                      fontSize="11"
                      textAnchor="middle"
                    >
                      {fmt(v)}
                      {tip}
                    </text>
                  </g>
                )
              }
              return (
                <circle key={i} cx={x(i)} cy={y(v ?? 0)} r={day === i ? 5 : 3}>
                  {tip}
                </circle>
              )
            })}
          </g>
        ))}
        {labels
          ? labels.map((v, i) => (
              <text key={v} x={52 + width * (i + 0.5)} y="235" textAnchor="middle">
                {v}
              </text>
            ))
          : [0, Math.floor(n / 2), n - 1].map((i) => (
              <text key={i} textAnchor="middle" x={x(i)} y="236">
                D{i + 1}
              </text>
            ))}
      </svg>
      <button
        onClick={() =>
          download(
            'synthetic-' + title.split(' (')[0] + '.svg',
            new XMLSerializer().serializeToString(ref.current!),
            'image/svg+xml',
          )
        }
      >
        Export SVG
      </button>
    </div>
  )
}
