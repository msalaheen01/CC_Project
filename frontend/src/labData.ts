export type Config = {
  scenario: string
  policies: string[]
  [key: string]: string | number | boolean | string[]
}
export interface Index {
  v3: {
    fields: Record<string, [string, number, number, number]>
    switches: Record<string, boolean>
    profiles: Record<string, Record<string, number | boolean>>
  }
  fields: Record<string, [string, number, number, number]>
  presets: Record<string, { label: string; description: string; config: Config }>
  saved: { id: number; config: Config; created_at: string }[]
}
export type Values = Record<string, number | null>
export interface Trace {
  id: number
  delay: number
  current_gap: number
  pending: number[]
  missed: number
  agency_waiting: boolean
  history: {
    day: number
    action: string
    minutes: number
    rank?: number
    reason?: string
    task?: number
  }[]
}
export interface Run {
  events: {
    seed: number
    cases: {
      id: number
      day: number
      opened: number
      priority: string
      worker: number
      tasks: {
        release: number
        due: number
        hard: number | null
        promise: boolean
        minutes: number
        inquiry: boolean
      }[]
    }[]
  }
  results: Record<
    string,
    {
      allocation?: Allocation[]
      change?: Values
      metrics: Values
      priorities: Record<string, Values>
      timeline: Values[]
      cases: Trace[]
      staff: Values[]
    }
  >
}
export interface LabResult {
  id: number
  config: Config
  scenario: string
  versions: Record<string, string>
  parameters: Record<string, number>
  version: string
  start: string
  limitations: string
  runs: Run[]
  summary: Record<string, Record<string, { mean: number | null; sd: number | null; n: number }>>
}
export const colors: Record<string, string> = {
  CARE: '#006e65',
  v2A: '#b22652',
  v2B: '#406717',
  v2C: '#006392',
  FIFO: '#345cc0',
  Static: '#ad4f09',
  EDF: '#82409b',
}
export const policyName = (p: string) =>
  p === 'Static'
    ? 'Static Priority'
    : p === 'CARE'
      ? 'CARE v1'
      : p.startsWith('v2')
        ? 'CARE ' + p
        : p
export const metrics: Record<string, string> = {
  missed_pct: 'Hard deadlines missed (%) ↓',
  missed: 'Hard deadlines missed ↓',
  hard_due: 'Hard deadlines due ·',
  mean_late: 'Mean lateness (days) ↓',
  max_late: 'Max lateness (days) ↓',
  early_risks: 'Early risk flags ·',
  review_mean: 'Mean review gap (days) ↓',
  review_median: 'Median gap (days) ↓',
  review_p95: 'P95 gap (days) ↓',
  max_delay: 'Max review delay (days) ↓',
  exceeded: 'Cases ever over interval ↓',
  exceeded_pct: 'Ever over interval (%) ↓',
  reviewed_pct: 'Cases reviewed (%) ↑',
  age: 'Time-weighted update age (days) ↓',
  max_age: 'Max update age (days) ↓',
  overdue_updates: 'Overdue update case-days ↓',
  update_frequency: 'Overdue case-days (%) ↓',
  agency_interval: 'Agency contact gap (days) ·',
  followups: 'Agency follow-ups ·',
  waiting: 'Unresolved agency inquiries ·',
  completed: 'Completed tasks ↑',
  actions: 'Actions performed ·',
  outstanding: 'Unfinished tasks ↓',
  overdue: 'Overdue tasks ↓',
  available: 'Capacity (min) ·',
  used: 'Used (min) ·',
  utilization: 'Utilization (%) ·',
  shortage: 'Summed daily shortfall (min) ↓',
  urgent: 'Unserved urgent actions ↓',
  scheduling_ms: 'Ranking & allocation (ms) ↓',
  cases: 'Cases ·',
}
export const displayPolicy = (p: string) =>
  p === 'CARE11' ? 'CARE 1.1' : p === 'CARE' ? 'CARE 1.0' : policyName(p)
export const fmt = (value: number | null) =>
  value === null ? '—' : value.toLocaleString('en-US', { maximumFractionDigits: 2 })
export function contrast(c: number | null, b: number | null) {
  if (c === null || b === null) return '—'
  const delta = c - b
  return (
    (delta > 0 ? '+' : '') +
    fmt(delta) +
    (b ? ' (' + (delta > 0 ? '+' : '') + fmt((100 * delta) / b) + '%)' : ' (base 0)')
  )
}
export function average(data: (number | null)[]) {
  const available = data.filter((v): v is number => v !== null)
  return available.length ? available.reduce((s, v) => s + v, 0) / available.length : null
}
export function download(name: string, text: string, type = 'text/plain') {
  const url = URL.createObjectURL(new Blob([text], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export interface Allocation {
  worker: number
  day: number
  available: number
  hard: number
  commitment: number
  review: number
  update: number
  followup: number
  other: number
  unused: number
  skipped: Record<string, string>
  excluded: Record<string, number>
  warnings: (string | number)[]
  escalations: number[]
  exceptions: { task: number; action: string; case: number; reason: string }[]
}
