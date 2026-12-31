import { useState, useEffect, type ReactNode } from 'react'
import { api } from './api'
import type { Page } from './types'

import { msg } from './helpers'
export function ErrorBox({ text }: { text: string }) {
  return <div role="alert">{text}</div>
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>
}
export function Load<T>({
  url,
  children,
  load,
}: {
  url: string
  children: (data: T) => ReactNode
  load?: (url: string) => Promise<T>
}) {
  const [state, set] = useState<{ url: string; data?: T; error?: string }>({ url: '' })
  const [retry, restart] = useState(0)
  useEffect(() => {
    let live = true
    const run = load ?? api<T>
    run(url)
      .then((data) => {
        if (live) set({ url, data })
      })
      .catch((e) => {
        if (live) set({ url, error: msg(e) })
      })
    return () => {
      live = false
    }
  }, [url, retry, load])
  if (state.url !== url) return <p role="status">Loading…</p>
  if (state.error)
    return (
      <>
        <ErrorBox text={state.error} />
        <button
          onClick={() => {
            set({ url: '' })
            restart(retry + 1)
          }}
        >
          Retry
        </button>
      </>
    )
  return <>{children(state.data!)}</>
}

export function Form({
  children,
  save,
  submit,
  cancel,
}: {
  children: ReactNode
  save: (data: Record<string, string>) => Promise<unknown>
  submit: string
  cancel?: () => void
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault()
        if (busy) return
        const fields = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
        setBusy(true)
        setError('')
        try {
          await save(fields)
        } catch (err) {
          setError(msg(err))
        } finally {
          setBusy(false)
        }
      }}
    >
      <fieldset disabled={busy}>
        {children}
        {error && <ErrorBox text={error} />}
        <div className="actions">
          <button className="primary" type="submit">
            {busy ? 'Working…' : submit}
          </button>
          {cancel && (
            <button type="button" onClick={cancel}>
              Cancel
            </button>
          )}
        </div>
      </fieldset>
    </form>
  )
}
export function Heading({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="heading">
      <h1>{title}</h1>
      <div className="actions">{children}</div>
    </div>
  )
}
export function Pager<T>({
  data,
  page,
  set,
}: {
  data: Page<T>
  page: number
  set: (n: number) => void
}) {
  return (
    <footer>
      <span>
        {data.count} {data.count === 1 ? 'record' : 'records'}
      </span>
      <div className="actions">
        <button disabled={!data.previous} onClick={() => set(page - 1)}>
          Previous
        </button>
        Page {page}
        <button disabled={!data.next} onClick={() => set(page + 1)}>
          Next
        </button>
      </div>
    </footer>
  )
}
export function Search({
  placeholder,
  value,
  onSearch,
}: {
  placeholder: string
  value: string
  onSearch: (s: string) => void
}) {
  return (
    <form
      className="search"
      onSubmit={(e) => {
        e.preventDefault()
        onSearch(String(new FormData(e.currentTarget).get('q')).trim())
      }}
    >
      <input
        key={value}
        type="search"
        name="q"
        aria-label={placeholder}
        placeholder={placeholder}
        defaultValue={value}
        onChange={(e) => {
          if (!e.target.value) onSearch('')
        }}
      />
      <button>Search</button>
    </form>
  )
}
