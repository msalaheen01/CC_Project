export interface Session {
  lab: boolean
  role: 'liaison' | 'supervisor' | 'administrator' | null
  name: string
  staff: number | null
  csrfToken: string
}
export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}
export interface Person {
  id: number
  first_name: string
  last_name: string
  preferred_name: string
  preferred_language: string
}
export interface Contact {
  id: number
  contact_type: string
  value: string
  is_primary: boolean
  is_active: boolean
}
export interface Address {
  id: number
  address_line_1: string
  address_line_2: string
  city: string
  state: string
  postal_code: string
  valid_from: string
  valid_until: string | null
  is_primary: boolean
}
export interface Ref {
  id: number
  name: string
  is_active?: boolean
  display_title?: string
  can_assign?: boolean
}
export interface Catalog {
  agencies: Ref[]
  categories: Ref[]
  staff: Ref[]
}
export interface Case {
  id: number
  case_number: string
  primary_constituent: number
  title: string
  description: string
  category: number
  status: string
  priority: string
  issue_location: string
  development: string
  management: string
  safety_concern: boolean
  opened_at: string
  owner: number | null
  agencies: number[]
}
export interface Activity {
  mail: number | null
  id: number
  summary: string
  detail: string
  occurred_at: string
  activity_type: string
  direction: string
  contact_result: string
}
export interface Event {
  id: number
  changed_at: string
  to_status: string
  reason: string
  outcome: string
  outcome_evidence_note: string
}
export interface Ownership {
  id: number
  staff: number
  reason: string
  started_at: string
  ended_at: string | null
}
export type Context = { user: Session; catalog: Catalog }
