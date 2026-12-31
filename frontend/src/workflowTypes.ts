export interface Member {
  id: number
  first_name: string
  last_name: string
  username?: string
  role: string
  display_title: string
  timezone: string
  is_active: boolean
  assigned_cases: number
  outstanding_tasks: number
  self_account: boolean
  managed_in_admin: boolean
}
export interface Shift {
  id: number
  starts_at: string
  ends_at: string
  available_minutes: number
}
export interface Dependency {
  followup: number | null
  id: number
  party: string
  agency: number | null
  description: string
  created_at: string
  resolved_at: string | null
  resolution_notes: string
}
export interface Review {
  id: number
  reviewer: number
  reviewed_at: string
  assessment: string
  next_action: string
}
export interface Flag {
  id: number
  flag_type: string
  applied_by: number
  applied_at: string
  reason: string
  removed_at: string | null
  removed_by: number | null
  removal_reason: string
}
export interface Deferral {
  id: number
  staff: number
  previous_due: string
  revised_due: string
  deferred_at: string
  reason: string
}
export interface Task {
  commitment: boolean
  id: number
  case: number
  case_number: string
  title: string
  instructions: string
  task_type: string
  staff: number
  due_at: string
  hard_deadline: string | null
  actionable_at: string
  estimated_minutes: number
  status: string
  overdue: boolean
  completed_at: string | null
  completed_by: number | null
  cancellation_reason: string
  dependency_id: number | null
  deferrals: Deferral[]
}
export const taskTypes = [
  'agency_follow_up',
  'constituent_update',
  'document_request',
  'case_review',
  'appointment',
  'escalation',
  'other',
]
export const localTime = (value: string) => {
  const d = new Date(value)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}
export const instant = (s: string) => new Date(s).toISOString()
