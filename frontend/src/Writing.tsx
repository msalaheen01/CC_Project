import type { ReactNode } from 'react'
import { useEffect, useRef, useState } from 'react'
import { api } from './api'
import { msg } from './helpers'
import type { Content } from './Letters'

const actions = {
  generate: 'Generate TKL',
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
  children: ReactNode
  details: ReactNode
  template: ReactNode
  dirty: boolean
  mode: 'off' | 'mock' | 'openai'
  url: string
  serial: number
  content: Content
  onApply: (values: Partial<Content>) => void
  onPending: (pending: boolean) => void
}

export default function Writing({
  children,
  details,
  template,
  dirty,
  mode,
  url,
  serial,
  content,
  onApply,
  onPending,
}: Props) {
  const [advanced, setAdvanced] = useState(false)
  const [showDetails, setShowDetails] = useState(false)
  const [compare, setCompare] = useState(false)
  const preview = useRef<HTMLElement | null>(null)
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
    setCompare(false)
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
      if (!current.signal.aborted) {
        setProposal({ ...result, original: content, paragraph })
        if (window.matchMedia('(max-width: 1050px)').matches) preview.current?.scrollIntoView()
      }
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

  const c = content
  const editingParagraph = proposal && proposal.paragraph !== null
  const bodyEditor = (
    <textarea
      className="tkbody"
      aria-label={proposal ? 'Proposed wording' : 'Letter body'}
      rows={editingParagraph ? 3 : 7}
      placeholder="Compose a letter or start typing here."
      value={proposal?.body ?? c.body}
      onChange={(e) =>
        proposal
          ? setProposal({ ...proposal, body: e.target.value })
          : onApply({ body: e.target.value, confirmed: false })
      }
    />
  )
  return (
    <div className="tkwork">
      <div className="tkinputs">
        {children}
        {mode !== 'off' && (
          <>
            <div className="tkpair">
              <label>
                Tone
                <select aria-label="Tone" value={tone} onChange={(e) => setTone(e.target.value)}>
                  <option>Professional</option>
                  <option>Warm</option>
                  <option>Formal</option>
                </select>
              </label>
              <label>
                Length
                <select aria-label="Length" value={length} onChange={(e) => setLength(e.target.value)}>
                  <option>Concise</option>
                  <option>Standard</option>
                  <option>Detailed</option>
                </select>
              </label>
            </div>
            <label>
              Writing instructions (optional)
              <textarea
                aria-label="Custom writing instructions"
                rows={2}
                maxLength={600}
                placeholder="For example, emphasize our follow-up efforts."
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
              />
            </label>
            <small>
              {mode === 'mock'
                ? 'Local demo · Sample wording only.'
                : 'OpenAI receives the issue, selected notes, outcome and preferences. Keep names and contact details out of free text.'}
            </small>
          </>
        )}
        {mode === 'off' && <p>AI is off. Compose from modules or type in the preview.</p>}
        <div className="actions">
          {loading ? (
            <>
              <span role="status">Preparing a revision…</span>
              <button type="button" onClick={reset}>
                Cancel request
              </button>
            </>
          ) : (
            mode !== 'off' && (
              <button
                className="primary"
                type="button"
                disabled={!!proposal}
                onClick={() => request('generate')}
              >
                Generate TKL
              </button>
            )
          )}
          {template}
        </div>
        {error && <p role="alert">{error} You can still compose from modules.</p>}
        {mode !== 'off' && !loading && !proposal && (
          <>
            <button
              type="button"
              className="tklink"
              aria-expanded={advanced}
              onClick={() => setAdvanced(!advanced)}
            >
              {advanced ? 'Hide editing tools' : 'More editing tools'}
            </button>
            {advanced && (
              <div className="tktools">
                <small>
                  Edits include the existing draft. Remove excluded details first. Paragraph edits use
                  only that paragraph and preferences.
                </small>
                <div className="actions">
                  {(['improve', 'shorten', 'expand', 'custom'] as const).map((action) => (
                    <button
                      type="button"
                      key={action}
                      disabled={action === 'custom' ? !instructions.trim() : !c.body.trim()}
                      onClick={() => request(action)}
                    >
                      {actions[action]}
                    </button>
                  ))}
                </div>
                <label>
                  Paragraph
                  <select
                    aria-label="Paragraph"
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
            )}
          </>
        )}
      </div>
      <section ref={preview} className="tkpreview">
        <div className="bar">
          <h3>{proposal ? 'Proposed revision' : 'Editable preview'}</h3>
          <button
            type="button"
            className="tklink"
            aria-expanded={showDetails}
            onClick={() => setShowDetails(!showDetails)}
          >
            {showDetails ? 'Hide details' : 'Letter details'}
          </button>
        </div>
        {showDetails && <div className="tkdetails">{details}</div>}
        <article className="tkpaper">
          <small>
            FICTIONAL DEMONSTRATION / DRAFT {proposal ? '· PROPOSAL' : dirty ? '· UNSAVED' : ''}
          </small>
          <h3>{c.office}</h3>
          <p>{c.date}</p>
          <p>{[c.recipient, c.address].filter(Boolean).join('\n')}</p>
          <p>{c.salutation}</p>
          {editingParagraph
            ? paragraphs.map((p, i) =>
                i % 2 ? null : i === proposal.paragraph ? (
                  <div key={i}>{bodyEditor}</div>
                ) : (
                  <p key={i}>{p}</p>
                ),
              )
            : bodyEditor}
          {proposal && proposal.outcome === null ? (
            <p>{c.wording}</p>
          ) : (
            <textarea
              aria-label={proposal ? 'Proposed outcome' : 'Outcome wording'}
              rows={3}
              placeholder="Outcome wording"
              value={proposal?.outcome ?? c.wording}
              onChange={(e) =>
                proposal
                  ? setProposal({ ...proposal, outcome: e.target.value })
                  : onApply({ wording: e.target.value, confirmed: false })
              }
            />
          )}
          <p>{c.closing}</p>
          <p>{c.signature}</p>
        </article>
        {proposal && (
          <>
            {stale && <p role="alert">The letter changed. Reject this proposal and generate again.</p>}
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
              <button
                type="button"
                className="tklink"
                aria-expanded={compare}
                onClick={() => setCompare(!compare)}
              >
                Compare with draft
              </button>
            </div>
            {compare && (
              <p className="tkoriginal">
                {c.body}
                {'\n\n'}
                {c.wording}
              </p>
            )}
          </>
        )}
      </section>
    </div>
  )
}
