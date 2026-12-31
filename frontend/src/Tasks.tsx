import { useState } from 'react'
import { api, all } from './api'
import { label, lookup, options, refs, stamp } from './helpers'
import { Empty, Form, Heading, Load, Pager, Search } from './ui'
import type { Page, Context, Case } from './types'
import { instant, taskTypes, type Dependency, type Task } from './workflowTypes'

export function TaskDirectory({ catalog }: Context) {
  const initial = location.hash.split('/')[1]
  const [filters, set] = useState<Record<string, string>>(
    initial ? { staff: initial, status: 'active' } : {},
  )
  const [page, move] = useState(1)
  const query = new URLSearchParams({ page: String(page) })
  Object.entries(filters).forEach(([k, v]) => {
    if (v) query.set(k, v)
  })
  function change(key: string, value: string) {
    set({ ...filters, [key]: value })
    move(1)
  }
  const select = (k: string) => ({
    value: filters[k] || '',
    onChange: (e: React.ChangeEvent<HTMLSelectElement>) => change(k, e.target.value),
  })
  return (
    <>
      <Heading title="Task directory" />
      <section className="panel">
        <div className="bar">
          <Search
            value={filters.search || ''}
            placeholder="Task, case title or number"
            onSearch={(v) => change('search', v)}
          />
          <label className="check">
            <input
              type="checkbox"
              checked={filters.overdue === 'true'}
              onChange={(e) => change('overdue', e.target.checked ? 'true' : '')}
            />
            Overdue only
          </label>
        </div>
        <div className="filters">
          <label>
            Staff
            <select {...select('staff')}>
              <option value="">All staff</option>
              {initial && !catalog.staff.some((r) => String(r.id) === initial) && (
                <option value={initial}>Inactive #{initial}</option>
              )}
              {refs(catalog.staff)}
            </select>
          </label>
          <label>
            Case ID
            <input
              type="number"
              min="1"
              value={filters.case || ''}
              onChange={(e) => change('case', e.target.value)}
            />
          </label>
          <label>
            Status
            <select {...select('status')}>
              <option value="">All statuses</option>
              <option value="active">Outstanding</option>
              {options(['pending', 'in_progress', 'completed', 'cancelled'])}
            </select>
          </label>
          <label>
            Task type
            <select {...select('task_type')}>
              <option value="">All types</option>
              {options(taskTypes)}
            </select>
          </label>
          <label>
            Due date (UTC)
            <input
              type="date"
              value={filters.due || ''}
              onChange={(e) => change('due', e.target.value)}
            />
          </label>
          <button
            onClick={() => {
              set({})
              move(1)
            }}
          >
            Reset
          </button>
        </div>
        <Load<Page<Task>> url={'tasks/?' + query}>
          {(data) =>
            data.count ? (
              <>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Task</th>
                        <th>Case</th>
                        <th>Assigned to</th>
                        <th>Status</th>
                        <th>Follow-up due</th>
                        <th>Hard deadline</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.results.map((t) => (
                        <tr key={t.id}>
                          <td>
                            <a className="title" href={'#cases/' + t.case}>
                              {t.title}
                            </a>
                            <small>{label(t.task_type)}</small>
                          </td>
                          <td>
                            <a href={'#cases/' + t.case}>{t.case_number}</a>
                            <small>#{t.case}</small>
                          </td>
                          <td>{lookup(catalog.staff, t.staff)}</td>
                          <td>{label(t.status)}</td>
                          <td>
                            {stamp(t.due_at)}
                            {t.overdue && <small className="high">Overdue</small>}
                          </td>
                          <td>{t.hard_deadline ? stamp(t.hard_deadline) : '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pager data={data} page={page} set={move} />
              </>
            ) : (
              <Empty>No matching tasks.</Empty>
            )
          }
        </Load>
      </section>
    </>
  )
}

type TaskProps = Context & { record: Case; done: () => void; dependencies: Dependency[] }

export function NewTask({ record, catalog, user, done, dependencies }: TaskProps) {
  return (
    <Form
      submit="Create task"
      save={async (v) => {
        await api('tasks/', {
          ...v,
          case: record.id,
          commitment: !!v.commitment,
          staff: v.staff || user.staff,
          dependency: v.dependency || null,
          actionable_at: v.actionable_at ? instant(v.actionable_at) : undefined,
          due_at: instant(v.due_at),
          hard_deadline: v.hard_deadline ? instant(v.hard_deadline) : null,
        })
        done()
      }}
    >
      <label>
        Task title
        <input required name="title" maxLength={200} />
      </label>
      <div className="grid">
        <label>
          Task type<select name="task_type">{options(taskTypes)}</select>
        </label>
        {user.role !== 'liaison' ? (
          <label>
            Assigned staff
            <select required name="staff" defaultValue={record.owner || ''}>
              <option value="">Choose staff with case access</option>
              {refs(catalog.staff)}
            </select>
          </label>
        ) : (
          <p>Assigned to you</p>
        )}
        <label>
          Estimated minutes
          <input required min="1" type="number" name="estimated_minutes" />
        </label>
        <label>
          Dependency
          <select name="dependency">
            <option value="">None</option>
            {dependencies
              .filter((d) => !d.resolved_at)
              .map((d) => (
                <option key={d.id} value={d.id}>
                  {d.description}
                </option>
              ))}
          </select>
        </label>
        <label>
          Earliest action (blank for now)
          <input type="datetime-local" name="actionable_at" />
        </label>
        <label>
          Follow-up due
          <input required type="datetime-local" name="due_at" />
        </label>
        <label>
          Hard deadline (optional)
          <input type="datetime-local" name="hard_deadline" />
        </label>
        <label className="check">
          <input type="checkbox" name="commitment" />
          Follow-up is an explicit staff commitment
        </label>
      </div>
      <label>
        Instructions (optional)
        <textarea name="instructions" />
      </label>
    </Form>
  )
}

export function TaskRow({
  task: t,
  catalog,
  user,
  done,
  dependencies,
}: TaskProps & { task: Task }) {
  const [op, set] = useState('')
  const active = ['pending', 'in_progress'].includes(t.status)
  const canEdit = user.role !== 'liaison' || user.staff === t.staff
  const dep = dependencies.find((d) => d.id === t.dependency_id)
  return (
    <article className="entry">
      <div className="bar">
        <strong>{t.title}</strong>
        <div className="actions">
          {t.overdue && <strong className="high">Overdue</strong>}
          <span className={'badge ' + (active ? 'new' : 'closed')}>{label(t.status)}</span>
        </div>
      </div>
      <small>
        {label(t.task_type)} · {lookup(catalog.staff, t.staff)} · {t.estimated_minutes} min
      </small>
      {t.instructions && <p>{t.instructions}</p>}
      <p>
        Due {stamp(t.due_at)}
        {t.commitment && <strong> · Staff commitment</strong>}
        {t.hard_deadline && <strong> · Hard deadline {stamp(t.hard_deadline)}</strong>}
      </p>
      <small>
        Actionable {stamp(t.actionable_at)}
        {dep && ' · ' + (dep.resolved_at ? 'Resolved: ' : 'Waiting: ') + dep.description}
      </small>
      {t.completed_at && (
        <small>
          Completed by {lookup(catalog.staff, t.completed_by)} · {stamp(t.completed_at)}
        </small>
      )}
      {t.cancellation_reason && <p>Cancelled: {t.cancellation_reason}</p>}
      {t.deferrals.map((d) => (
        <p key={d.id}>
          <small>
            Deferred by {lookup(catalog.staff, d.staff)} on {stamp(d.deferred_at)} ·{' '}
            {stamp(d.previous_due)} → {stamp(d.revised_due)}
          </small>
          {d.reason}
        </p>
      ))}
      {active &&
        canEdit &&
        (op ? (
          <Form
            key={op}
            submit={'Confirm ' + op}
            cancel={() => set('')}
            save={async (v) => {
              await api('tasks/' + t.id + '/' + op + '/', {
                ...v,
                revised_due: v.revised_due ? instant(v.revised_due) : undefined,
              })
              done()
            }}
          >
            {op === 'defer' && (
              <label>
                Revised due
                <input type="datetime-local" required name="revised_due" />
              </label>
            )}
            {['defer', 'cancel'].includes(op) && (
              <label>
                Task reason
                <input required name="reason" />
              </label>
            )}
            {op === 'reassign' && (
              <label>
                New assignee
                <select name="staff" required>
                  <option value="">Choose staff with case access</option>
                  {refs(catalog.staff.filter((r) => r.id !== t.staff))}
                </select>
              </label>
            )}
          </Form>
        ) : (
          <div className="actions">
            {['start', 'complete', 'defer', 'cancel', 'reassign']
              .filter(
                (k) =>
                  !(k === 'start' && t.status !== 'pending') &&
                  !(k === 'reassign' && user.role === 'liaison'),
              )
              .map((k) => (
                <button key={k} onClick={() => set(k)}>
                  {label(k)} task
                </button>
              ))}
          </div>
        ))}
    </article>
  )
}

export function TaskPanel(props: TaskProps) {
  return (
    <Load<Task[]> url={'tasks/?case=' + props.record.id} load={all<Task>}>
      {(rows) => (
        <>
          {[true, false].map((active) => {
            const items = rows.filter(
              (t) => ['pending', 'in_progress'].includes(t.status) === active,
            )
            return (
              <div key={String(active)}>
                <h3>
                  {active ? 'Outstanding' : 'Completed and cancelled'} ({items.length})
                </h3>
                {items.map((t) => (
                  <TaskRow key={t.id} {...props} task={t} />
                ))}
              </div>
            )
          })}
        </>
      )}
    </Load>
  )
}
