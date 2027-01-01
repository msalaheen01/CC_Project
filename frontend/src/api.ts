import type { Page, Session } from './types'

let token = ''
function explain(value: unknown): string {
  if (Array.isArray(value)) return value.map(explain).join(' ')
  if (value && typeof value === 'object')
    return Object.entries(value)
      .map(
        ([k, v]) =>
          (['detail', '__all__', 'non_field_errors'].includes(k)
            ? ''
            : k.replaceAll('_', ' ') + ': ') + explain(v),
      )
      .join(' · ')
  return String(value)
}

export async function api<T>(
  path: string,
  body?: unknown,
  method = body === undefined ? 'GET' : 'POST',
  signal?: AbortSignal,
): Promise<T> {
  const response = await fetch('/api/' + path, {
    method,
    signal,
    credentials: 'same-origin',
    cache: 'no-store',
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': token },
    body: JSON.stringify(body),
  })
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    if (response.status === 403 && (path !== 'session/' || method === 'DELETE')) {
      const session = await api<Session>('session/')
      window.dispatchEvent(new CustomEvent('session-check', { detail: session }))
    }
    if (response.status === 404)
      throw Error('Record or page unavailable. Check your access or return to the directory.')
    throw Error(data ? explain(data) : 'Cannot reach the service. Please try again.')
  }
  if (!data) throw Error('Unexpected server response. Check the Django connection.')
  if (path === 'session/') token = data.csrfToken
  return data
}

export async function all<T>(path: string): Promise<T[]> {
  const rows: T[] = []
  for (let i = 1; ; i++) {
    const page = await api<Page<T>>(path + (path.includes('?') ? '&' : '?') + 'page=' + i)
    rows.push(...page.results)
    if (!page.next) return rows
  }
}
