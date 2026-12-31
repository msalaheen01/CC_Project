import { useState } from 'react'
import { api, all } from './api'
import { label, options, stamp } from './helpers'
import { Form, Heading, Load, Pager, Search, Empty } from './ui'
import type { Session, Page } from './types'
import { instant, localTime, type Member, type Shift } from './workflowTypes'

function Editor({
  person,
  done,
  cancel,
}: {
  person?: Member
  done: () => void
  cancel: () => void
}) {
  return (
    <Form
      submit={person ? 'Save staff' : 'Create account'}
      cancel={cancel}
      save={async (values) => {
        const path = person ? 'team/' + person.id + '/' : 'team/'
        await api(path, values, person ? 'PATCH' : 'POST')
        done()
      }}
    >
      {!person && (
        <div className="grid">
          <label>
            Username
            <input required autoComplete="off" name="username" />
          </label>
          <label>
            Initial password
            <input type="password" autoComplete="new-password" name="password" required />
          </label>
        </div>
      )}
      <div className="grid">
        <label>
          First name
          <input name="first_name" required defaultValue={person?.first_name} />
        </label>
        <label>
          Last name
          <input name="last_name" required defaultValue={person?.last_name} />
        </label>
        <label>
          Job title
          <input name="display_title" required defaultValue={person?.display_title} />
        </label>
        <label>
          Time zone
          <input name="timezone" required defaultValue={person?.timezone || 'America/New_York'} />
        </label>
        {!person?.self_account && (
          <>
            <label>
              Role
              <select required name="role" defaultValue={person?.role || 'liaison'}>
                {options(['liaison', 'supervisor', 'administrator'])}
              </select>
            </label>
            <label>
              Account status
              <select
                name="is_active"
                defaultValue={person?.is_active === false ? 'false' : 'true'}
              >
                <option value="true">Active</option>
                <option value="false">Inactive</option>
              </select>
            </label>
          </>
        )}
      </div>
      {person && (
        <small>
          Deactivation keeps {person.assigned_cases} assignments and {person.outstanding_tasks}{' '}
          outstanding tasks. Reassign these separately.
        </small>
      )}
    </Form>
  )
}

function Schedule({ person, admin }: { person: Member; admin: boolean }) {
  const [edit, set] = useState<Shift | null>(),
    [revision, refresh] = useState(0)
  return (
    <section className="panel pad">
      <div className="bar">
        <h2>Work schedule</h2>
        {admin && <button onClick={() => set(null)}>Add shift</button>}
      </div>
      <small>
        Times in {Intl.DateTimeFormat().resolvedOptions().timeZone} (browser). Staff time zone:{' '}
        {person.timezone}. Leave days off blank or set capacity to zero for an absence.
      </small>
      {edit !== undefined && (
        <Form
          key={'form-' + (edit?.id || 0)}
          submit="Save shift"
          cancel={() => set(undefined)}
          save={async (v) => {
            const values = {
              starts_at: instant(v.starts_at),
              ends_at: instant(v.ends_at),
              available_minutes: v.available_minutes,
            }
            if (edit) await api('shifts/' + edit.id + '/', values, 'PATCH')
            else await api('shifts/', { ...values, staff: person.id })
            set(undefined)
            refresh(revision + 1)
          }}
        >
          <div className="grid">
            <label>
              Shift start
              <input
                type="datetime-local"
                required
                name="starts_at"
                defaultValue={(edit && localTime(edit.starts_at)) || ''}
              />
            </label>
            <label>
              Shift end
              <input
                type="datetime-local"
                required
                name="ends_at"
                defaultValue={(edit && localTime(edit.ends_at)) || ''}
              />
            </label>
          </div>
          <label>
            Available casework minutes
            <input
              name="available_minutes"
              type="number"
              min="0"
              required
              defaultValue={edit?.available_minutes}
            />
          </label>
        </Form>
      )}
      <Load<Shift[]> key={revision} url={'shifts/?staff=' + person.id} load={all<Shift>}>
        {(rows) =>
          rows.length ? (
            rows.map((s) => (
              <div className="row" key={s.id}>
                <div>
                  {stamp(s.starts_at)} – {stamp(s.ends_at)}
                  <small>{s.available_minutes} minutes available</small>
                </div>
                {admin && <button onClick={() => set(s)}>Edit shift</button>}
              </div>
            ))
          ) : (
            <Empty>No shifts recorded.</Empty>
          )
        }
      </Load>
    </section>
  )
}

export function Team({ user, changed }: { user: Session; changed: () => void }) {
  const [search, find] = useState(''),
    [page, setPage] = useState(1),
    [selected, set] = useState<Member | null>()
  const admin = user.role === 'administrator'
  const close = () => set(undefined)
  if (selected !== undefined)
    return (
      <>
        <Heading
          title={selected ? selected.first_name + ' ' + selected.last_name : 'New staff account'}
        >
          <button onClick={close}>Back to staff</button>
        </Heading>
        <section className="panel pad">
          {selected && (
            <>
              <div className="actions">
                {selected.username} · {label(selected.role) || 'No role'} ·{' '}
                {selected.is_active ? 'Active' : 'Inactive'}
              </div>
              <div className="actions">
                <a href={'#cases/team/' + selected.id}>{selected.assigned_cases} assigned cases</a>
                <a href={'#tasks/' + selected.id}>{selected.outstanding_tasks} outstanding tasks</a>
              </div>
            </>
          )}
          {admin && !selected?.managed_in_admin ? (
            <Editor
              person={selected || undefined}
              done={() => {
                close()
                changed()
              }}
              cancel={close}
            />
          ) : (
            <small>
              {selected?.display_title}
              {selected?.managed_in_admin ? ' · Managed in Django Admin' : ''}
            </small>
          )}
        </section>
        {selected && <Schedule person={selected} admin={admin} />}
      </>
    )
  return (
    <>
      <Heading title="Staff directory">
        {admin && (
          <button className="primary" onClick={() => set(null)}>
            + New staff
          </button>
        )}
      </Heading>
      <section className="panel">
        <div className="bar">
          <Search
            placeholder="Name or job title"
            value={search}
            onSearch={(v) => {
              find(v)
              setPage(1)
            }}
          />
        </div>
        <Load<Page<Member>> url={'team/?search=' + encodeURIComponent(search) + '&page=' + page}>
          {(data) =>
            data.count ? (
              <>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Staff member</th>
                        <th>Role</th>
                        <th>Status</th>
                        <th>Assigned cases</th>
                        <th>Open tasks</th>
                        <th>Profile & shifts</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.results.map((p) => (
                        <tr key={p.id}>
                          <td>
                            <strong>
                              {p.first_name} {p.last_name}
                            </strong>
                            <small>
                              {p.display_title} · #{p.id}
                            </small>
                          </td>
                          <td>{label(p.role) || 'No role'}</td>
                          <td>
                            {p.is_active ? 'Active' : 'Inactive'}
                            {!p.is_active && p.assigned_cases + p.outstanding_tasks > 0 && (
                              <small className="high">Reassignment needed</small>
                            )}
                          </td>
                          <td>
                            <a href={'#cases/team/' + p.id}>{p.assigned_cases}</a>
                          </td>
                          <td>
                            <a href={'#tasks/' + p.id}>{p.outstanding_tasks}</a>
                          </td>
                          <td>
                            <button onClick={() => set(p)}>View staff</button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Pager data={data} page={page} set={setPage} />
              </>
            ) : (
              <Empty>No staff found.</Empty>
            )
          }
        </Load>
      </section>
    </>
  )
}
