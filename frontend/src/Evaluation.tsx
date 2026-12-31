import { useState } from 'react'
import { api } from './api'
import { ErrorBox, Heading, Load } from './ui'
import { msg } from './helpers'
import { SimulationResults, type V3Result } from './SimulationResults'
import { LabResults } from './LabResults'
import {
  colors,
  displayPolicy,
  policyName,
  type Config,
  type Index,
  type LabResult,
} from './labData'

function Lab({ index }: { index: Index }) {
  const [config, set] = useState(index.presets.normal.config)
  const [result, show] = useState<LabResult | V3Result>()
  const [saved, store] = useState(index.saved)
  const [busy, wait] = useState(''),
    [error, fail] = useState('')
  const [expanded, expand] = useState(true)
  const [selected, pick] = useState('')
  const change = (patch: Partial<Config>) => set({ ...config, ...patch } as Config)
  const modern = config.engine === '3.0'
  const settings = (profile: string) => ({
    engine: '3.0',
    profile,
    ...Object.fromEntries(Object.entries(index.v3.fields).map(([k, v]) => [k, v[1]])),
    ...index.v3.switches,
    ...index.v3.profiles[profile],
  })
  const switches: Record<string, string> = {
    coverage: 'Urgent coverage',
    bundle: 'Combine compatible actions',
    lifecycle: 'Resolve and close',
    timed: 'Use shift completion times',
  }
  async function run(id?: string) {
    wait(id ? 'Loading recorded experiment…' : 'Running paired synthetic simulations…')
    fail('')
    try {
      const data = await api<LabResult | V3Result>(
        id ? 'lab/' + id + '/' : 'lab/',
        id ? undefined : config,
      )
      if (!id)
        store([
          { id: data.id, config: data.config, created_at: new Date().toISOString() },
          ...saved,
        ])
      set({ ...index.presets[data.config.scenario].config, ...data.config })
      pick(String(data.id))
      show(data)
      expand(false)
    } catch (e) {
      fail(msg(e))
    } finally {
      wait('')
    }
  }
  return (
    <>
      <Heading title="CARE Evaluation Lab">
        <span className="badge new">Research · Synthetic data</span>
      </Heading>
      <section className="panel pad labConfig">
        <div className="bar">
          <h2>Experiment setup</h2>
          <button onClick={() => expand(!expanded)}>
            {expanded ? 'Collapse settings' : 'Edit settings'}
          </button>
        </div>
        <fieldset disabled={!!busy}>
          <div className="labSaved">
            <label>
              Saved experiments
              <select value={selected} onChange={(e) => pick(e.target.value)}>
                <option value="">Choose a completed run</option>
                {saved.map((r) => (
                  <option key={r.id} value={r.id}>
                    #{r.id} · {r.config.engine === '3.0' ? 'Simulation 3' : 'Historical'} ·{' '}
                    {index.presets[r.config.scenario].label} · {r.config.initial} cases · seed{' '}
                    {r.config.seed} · {r.config.days} days
                  </option>
                ))}
              </select>
            </label>
            <button disabled={!selected} onClick={() => run(selected)}>
              Load results
            </button>
          </div>
          {expanded && (
            <>
              <label>
                Simulation version
                <select
                  value={modern ? '3.0' : '2.0'}
                  onChange={(e) =>
                    set(
                      e.target.value === '3.0'
                        ? {
                            ...config,
                            ...settings('provisional'),
                            policies: ['CARE11', 'CARE', 'EDF'],
                          }
                        : index.presets[config.scenario].config,
                    )
                  }
                >
                  <option value="2.0">2.0 · Historical</option>
                  <option value="3.0">3.0 · Experimental</option>
                </select>
              </label>
              <label>
                Scenario
                <select
                  value={config.scenario}
                  onChange={(e) => {
                    const next = index.presets[e.target.value].config
                    set(
                      modern
                        ? {
                            ...config,
                            ...next,
                            ...Object.fromEntries(
                              Object.keys(index.v3.fields).map((k) => [k, config[k]]),
                            ),
                            policies: config.policies,
                            designation: config.designation,
                          }
                        : next,
                    )
                  }}
                >
                  {Object.entries(index.presets).map(([k, p]) => (
                    <option key={k} value={k}>
                      {p.label}
                    </option>
                  ))}
                </select>
              </label>
              <small>
                {index.presets[config.scenario].description} Priority shares must total 100%.
              </small>
              <label>
                Experiment designation
                <select
                  value={String(config.designation)}
                  onChange={(e) => change({ designation: e.target.value })}
                >
                  {['development', 'held-out', 'diagnostic', 'sensitivity'].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              </label>
              {modern && (
                <>
                  <label>
                    Operational profile
                    <select
                      value={String(config.profile)}
                      onChange={(e) => change(settings(e.target.value))}
                    >
                      <option value="provisional">Provisional</option>
                      <option value="stress">Stress · 25% hard, 30% commitments</option>
                      <option value="no-deadlines">No hard deadlines</option>
                      <option value="parity">Legacy inputs · parity check</option>
                    </select>
                  </label>
                  <small>
                    Synthetic starting values. The remaining contact share represents failed
                    attempts. Choosing a profile resets operational settings.
                  </small>
                  <fieldset disabled={config.profile === 'parity'}>
                    <div className="labFields">
                      {Object.entries(index.v3.fields).map(([k, [text, , min, max]]) => (
                        <label key={k}>
                          {text}
                          <input
                            type="number"
                            min={min}
                            max={max}
                            required
                            value={String(config[k])}
                            onChange={(e) =>
                              change({ [k]: e.target.value === '' ? '' : Number(e.target.value) })
                            }
                          />
                        </label>
                      ))}
                    </div>
                    <div className="actions">
                      {Object.entries(switches).map(([k, text]) => (
                        <label key={k} className="check">
                          <input
                            type="checkbox"
                            checked={Boolean(config[k])}
                            onChange={(e) => change({ [k]: e.target.checked })}
                          />
                          {text}
                        </label>
                      ))}
                    </div>
                  </fieldset>
                </>
              )}
              <small>
                Labels describe intended use. Track unused seeds separately. A protects reviews, B
                updates, C both. Production stays on CARE 1.1.
              </small>
              <div className="labFields">
                {Object.entries(index.fields).map(([k, [text, , min, max]]) => (
                  <label key={k}>
                    {text}
                    <input
                      type="number"
                      min={min}
                      max={max}
                      required
                      value={String(config[k])}
                      onChange={(e) =>
                        change({ [k]: e.target.value === '' ? '' : Number(e.target.value) })
                      }
                    />
                  </label>
                ))}
              </div>
              <div className="actions">
                {(modern ? ['CARE11', ...Object.keys(colors)] : Object.keys(colors)).map((p) => (
                  <label className="check" key={p} style={{ color: colors[p] }}>
                    <input
                      type="checkbox"
                      disabled={!modern && p === 'CARE'}
                      checked={config.policies.includes(p)}
                      onChange={(e) =>
                        change({
                          policies: e.target.checked
                            ? [...config.policies, p]
                            : config.policies.filter((v) => v !== p),
                        })
                      }
                    />
                    {modern ? displayPolicy(p) : policyName(p)}
                  </label>
                ))}
              </div>
            </>
          )}
          <div className="actions">
            <button className="primary" onClick={() => run()}>
              {expanded ? 'Run simulation' : 'Repeat experiment'}
            </button>
            <span role="status">
              {busy || (result ? 'Completed · Experiment ' + result.id : 'Ready')}
            </span>
          </div>
          {busy && <progress aria-label="Experiment progress" />}
          {error && <ErrorBox text={error} />}
        </fieldset>
      </section>
      {result &&
        ('manifest' in result ? (
          <SimulationResults key={result.id} data={result} />
        ) : (
          <LabResults key={result.id} data={result} />
        ))}
    </>
  )
}
export default function Evaluation() {
  return <Load<Index> url="lab/">{(index) => <Lab index={index} />}</Load>
}
