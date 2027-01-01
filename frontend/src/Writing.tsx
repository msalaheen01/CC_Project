import { useEffect, useRef, useState } from 'react'
import { api } from './api'
import { msg } from './helpers'
import type { Content } from './Letters'

const actions = {
  generate: 'Generate letter',
  improve: 'Improve existing draft',
  shorten: 'Shorten',
  expand: 'Expand using existing facts only',
  paragraph: 'Regenerate paragraph',
  custom: 'Apply custom writing instruction',
}
type Action = keyof typeof actions
type Result = { body: string; outcome: string | null }
type Proposal = Result & { original: Content; paragraph: number | null }
type Props = {
  mode: 'off' | 'mock' | 'openai'
  url: string
  serial: number
  content: Content
  onApply: (values: Partial<Content>) => void
  onPending: (pending: boolean) => void
}

export default function Writing({ mode, url, serial, content, onApply, onPending }: Props) {
  const [tone, setTone] = useState('Professional')
  const [length, setLength] = useState('Concise')
  const [instructions, setInstructions] = useState('')
  const [index, setIndex] = useState(0)
  const [proposal, setProposal] = useState<Proposal | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const controller = useRef<AbortController | null>(null)
  useEffect(() => () => controller.current?.abort(), [])

  const paragraphs = content.body.split(/(\n\s*\n)/)
  const targets = paragraphs
    .map((text, i) => ({ text, i }))
    .filter((p) => p.i % 2 === 0 && p.text.trim())
  const target = targets.find((p) => p.i === index) ?? targets[0]
  const stale = proposal && content !== proposal.original
  function reset() {
    controller.current?.abort()
    setProposal(null)
    setLoading(false)
    onPending(false)
    setError('')
  }
  async function request(action: Action) {
    const paragraph = action === 'paragraph' ? target.i : null
    const draft = paragraph !== null ? paragraphs[paragraph] : action === 'generate' ? '' : content.body
    if (
      content.modules.some(
        (m) => !m.enabled && m.text.trim() && draft.toLowerCase().includes(m.text.trim().toLowerCase()),
      )
    ) {
      setError('Remove excluded module text from the draft or generate from modules.')
      return
    }
    const body = {
      serial,
      action,
      draft,
      style: tone,
      length,
      custom_instructions: instructions,
      ...(paragraph === null
        ? {
            issue: content.issue,
            modules: content.modules.filter((m) => m.enabled && m.text.trim()),
            outcome_source: content.outcome,
            outcome: content.outcome ? content.wording : '',
          }
        : {}),
    }
    const current = new AbortController()
    controller.current = current
    setError('')
    setLoading(true)
    onPending(true)
    try {
      const result = await api<Result>(url + 'suggest/', body, 'POST', current.signal)
      if (!current.signal.aborted) setProposal({ ...result, original: content, paragraph })
    } catch (e) {
      if (!current.signal.aborted) {
        setError(msg(e))
        onPending(false)
      }
    } finally {
      if (!current.signal.aborted) setLoading(false)
    }
  }
  function accept() {
    if (!proposal || stale) return
    let body = proposal.body
    if (proposal.paragraph !== null) {
      body = paragraphs.map((text, i) => (i === proposal.paragraph ? proposal.body : text)).join('')
    }
    if (body.length > 16000) {
      setError('Shorten the proposal to fit the letter body.')
      return
    }
    onApply({ body, wording: proposal.outcome ?? content.wording, confirmed: false })
    reset()
  }
  if (mode === 'off')
    return (
      <p className="tkassist">
        AI writing is off. You can still compose from modules or edit the letter directly.
      </p>
    )
  return (
    <section className="tkassist" aria-label="Writing assistance">
      <h3>AI writing assistance</h3>
      {mode === 'mock' ? (
        <strong>Local demonstration · Sample wording only</strong>
      ) : (
        <p>
          Requests send writing inputs to OpenAI. Use fictional details only. Remove names, addresses and
          contact details from all text, including instructions. Automatic checks can miss identifiers.
        </p>
      )}
      {!loading && !proposal && (
        <>
          <div className="tkgrid">
            <label>
              Tone
              <select value={tone} onChange={(e) => setTone(e.target.value)}>
                <option>Professional</option>
                <option>Warm</option>
                <option>Formal</option>
              </select>
            </label>
            <label>
              Length
              <select value={length} onChange={(e) => setLength(e.target.value)}>
                <option>Concise</option>
                <option>Standard</option>
                <option>Detailed</option>
              </select>
            </label>
          </div>
          <label>
            Custom writing instructions
            <textarea aria-label="Custom writing instructions"
              rows={2}
              maxLength={600}
              placeholder="For example, emphasize our follow-up efforts."
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
            />
          </label>
          <small>
            Generate uses the issue, enabled modules and outcome. Editing also sends the current body,
            including any text left from excluded modules. Paragraph requests send only the selected
            paragraph and writing preferences.
          </small>
          <div className="actions">
            {(Object.keys(actions) as Action[])
              .filter((a) => a !== 'paragraph')
              .map((a) => (
                <button
                  key={a}
                  type="button"
                  onClick={() => request(a)}
                  disabled={
                    a === 'custom' ? !instructions.trim() : a !== 'generate' && !content.body.trim()
                  }
                >
                  {actions[a]}
                </button>
              ))}
          </div>
          <div className="actions">
            <label>
              Paragraph
              <select aria-label="Paragraph"
                disabled={!target}
                value={target?.i ?? ''}
                onChange={(e) => setIndex(Number(e.target.value))}
              >
                {targets.map((p, n) => (
                  <option key={p.i} value={p.i}>
                    {n + 1}. {p.text.slice(0, 45)}
                  </option>
                ))}
              </select>
            </label>
            <button type="button" disabled={!target} onClick={() => request('paragraph')}>
              {actions.paragraph}
            </button>
          </div>
        </>
      )}
      {loading && (
        <div className="actions">
          <span role="status">Preparing a revision…</span>
          <button type="button" onClick={reset}>
            Cancel request
          </button>
        </div>
      )}
      {proposal && (
        <>
          <p>
            Check wording and facts before accepting. Acceptance updates the editor only. Save
            separately.
          </p>
          <div className="tkgrid">
            <div>
              <strong>Current wording</strong>
              <p className="tkoriginal">
                {proposal.paragraph === null ? content.body : paragraphs[proposal.paragraph]}
              </p>
              {proposal.outcome !== null && <p>{content.wording}</p>}
            </div>
            <div>
              <label>
                Proposed wording
                <textarea aria-label="Proposed wording"
                  rows={8}
                  value={proposal.body}
                  onChange={(e) => setProposal({ ...proposal, body: e.target.value })}
                />
              </label>
              {proposal.outcome !== null && (
                <label>
                  Proposed outcome
                  <textarea aria-label="Proposed outcome"
                    rows={3}
                    value={proposal.outcome}
                    onChange={(e) => setProposal({ ...proposal, outcome: e.target.value })}
                  />
                </label>
              )}
            </div>
          </div>
          {stale && (
            <p role="alert">Your draft has changed. Reject this proposal and request a new one.</p>
          )}
          <div className="actions">
            <button
              type="button"
              className="primary"
              disabled={!!stale || !proposal.body.trim() || proposal.outcome?.trim() === ''}
              onClick={accept}
            >
              Accept revision
            </button>
            <button type="button" onClick={reset}>
              Reject revision
            </button>
          </div>
        </>
      )}
      {error && <p role="alert">{error}</p>}
    </section>
  )
}
