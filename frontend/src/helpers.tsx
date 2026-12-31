import type { Person, Ref } from './types'
export const label = (s: string) => s.charAt(0).toUpperCase() + s.slice(1).replaceAll('_', ' ')
export const name = (p: Person) => p.first_name + ' ' + p.last_name
export const date = (s: string) =>
  new Date(s).toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
export const stamp = (s: string) =>
  date(s) + ' · ' + new Date(s).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
export const refName = (r: Ref) => r.name || (r.display_title || 'Staff') + ' #' + r.id
export const lookup = (list: Ref[], id: number | null) =>
  id ? refName(list.find((r) => r.id === id) ?? { id, name: 'Record #' + id }) : 'Unassigned'
export const go = (path: string) => {
  location.hash = path
}
export const options = (values: string[]) =>
  values.map((v) => (
    <option key={v} value={v}>
      {label(v)}
    </option>
  ))
export const refs = (values: Ref[]) =>
  values.map((r) => (
    <option key={r.id} value={r.id}>
      {refName(r)}
    </option>
  ))
export const msg = (e: unknown) => (e instanceof Error ? e.message : 'Please try again.')
