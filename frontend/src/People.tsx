import { useState } from 'react'
import type { Person, Contact, Address, Context } from './types'
import { Form, Heading, Load, Empty } from './ui'
import { api, all } from './api'
import { go, label, name, options } from './helpers'
import { CaseTable } from './Directory'

export function PersonForm({
  person,
  done,
  cancel,
}: {
  person?: Person
  done: (p: Person) => void
  cancel: () => void
}) {
  return (
    <Form
      submit={person ? 'Save changes' : 'Register constituent'}
      cancel={cancel}
      save={async (data) => {
        const result = await api<Person>(
          person ? 'constituents/' + person.id + '/' : 'constituents/',
          data,
          person ? 'PATCH' : 'POST',
        )
        done(result)
      }}
    >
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
          Preferred name (optional)
          <input name="preferred_name" defaultValue={person?.preferred_name} />
        </label>
        <label>
          Preferred language
          <input name="preferred_language" required defaultValue={person?.preferred_language} />
        </label>
      </div>
    </Form>
  )
}
export function Register() {
  return (
    <>
      <Heading title="Register constituent" />
      <section className="panel pad">
        <PersonForm done={(p) => go('constituents/' + p.id)} cancel={() => go('constituents')} />
      </section>
    </>
  )
}

function Details({ id, address = false }: { id: string; address?: boolean }) {
  const [edit, set] = useState<number>()
  const [version, update] = useState(0)
  const path = address ? 'addresses/' : 'contacts/'
  const title = address ? 'address' : 'contact'
  return (
    <section className="panel pad">
      <div className="bar">
        <h2>{address ? 'Addresses' : 'Contact information'}</h2>
        <button onClick={() => set(0)}>+ Add {title}</button>
      </div>
      <Load<(Contact | Address)[]>
        key={version}
        url={path + '?constituent=' + id}
        load={all<Contact | Address>}
      >
        {(rows) => {
          const item = rows.find((r) => r.id === edit)
          const a = item as Address | undefined,
            c = item as Contact | undefined
          return edit !== undefined ? (
            <Form
              key={edit}
              submit={'Save ' + title}
              cancel={() => set(undefined)}
              save={async (data) => {
                const payload = {
                  ...data,
                  is_primary: !!data.is_primary,
                  ...(address
                    ? { valid_until: data.valid_until || null }
                    : { is_active: !!data.is_active }),
                }
                if (edit) await api(path + edit + '/', payload, 'PATCH')
                else await api(path, { ...payload, constituent: id })
                set(undefined)
                update(version + 1)
              }}
            >
              {address ? (
                <>
                  <label>
                    Street address
                    <input required name="address_line_1" defaultValue={a?.address_line_1} />
                  </label>
                  <label>
                    Unit (optional)
                    <input name="address_line_2" defaultValue={a?.address_line_2} />
                  </label>
                  <label>
                    City
                    <input name="city" required defaultValue={a?.city} />
                  </label>
                  <div className="grid">
                    <label>
                      State
                      <input name="state" required defaultValue={a?.state} />
                    </label>
                    <label>
                      Postal code
                      <input name="postal_code" required defaultValue={a?.postal_code} />
                    </label>
                    <label>
                      Valid from
                      <input name="valid_from" type="date" required defaultValue={a?.valid_from} />
                    </label>
                    <label>
                      Valid until (optional)
                      <input name="valid_until" type="date" defaultValue={a?.valid_until || ''} />
                    </label>
                  </div>
                </>
              ) : (
                <>
                  <label>
                    Contact type
                    <select name="contact_type" defaultValue={c?.contact_type}>
                      {options(['phone', 'email'])}
                    </select>
                  </label>
                  <label>
                    Phone number or email
                    <input name="value" required defaultValue={c?.value} />
                  </label>
                  <label className="check">
                    <input type="checkbox" name="is_active" defaultChecked={c?.is_active ?? true} />
                    Active
                  </label>
                </>
              )}
              <label className="check">
                <input type="checkbox" name="is_primary" defaultChecked={item?.is_primary} />
                Primary
              </label>
            </Form>
          ) : rows.length ? (
            rows.map((r) => (
              <div className="row" key={r.id}>
                <div>
                  {'value' in r ? (
                    <>
                      <strong>{r.value}</strong>
                      <small>
                        {label(r.contact_type)}
                        {!r.is_active ? ' · Inactive' : ''}
                      </small>
                    </>
                  ) : (
                    <>
                      <strong>
                        {[r.address_line_1, r.address_line_2, r.city, r.state, r.postal_code]
                          .filter(Boolean)
                          .join(', ')}
                      </strong>
                      <small>
                        {r.valid_from} – {r.valid_until || 'Present'}
                      </small>
                    </>
                  )}
                  {r.is_primary && <small>Primary</small>}
                </div>
                <button onClick={() => set(r.id)}>Edit {title}</button>
              </div>
            ))
          ) : (
            <Empty>No {title} recorded.</Empty>
          )
        }}
      </Load>
    </section>
  )
}

export function Profile({ id, catalog }: Context & { id: string }) {
  const [editing, set] = useState(false),
    [version, update] = useState(0)
  return (
    <Load<Person> key={version} url={'constituents/' + id + '/'}>
      {(p) => (
        <>
          <Heading title={name(p)}>
            <button onClick={() => set(true)}>Edit profile</button>
            <a className="primary" href={'#cases/new/' + id}>
              + New case
            </a>
          </Heading>
          {editing ? (
            <section className="panel pad">
              <PersonForm
                person={p}
                cancel={() => set(false)}
                done={() => {
                  set(false)
                  update(version + 1)
                }}
              />
            </section>
          ) : (
            <p>
              Constituent #{id} · {p.preferred_language}
              {p.preferred_name ? ' · Prefers ' + p.preferred_name : ''}
            </p>
          )}
          <div className="grid">
            <Details id={id} />
            <Details id={id} address />
          </div>
          <section className="panel">
            <div className="bar">
              <h2>Associated cases</h2>
            </div>
            <CaseTable query={'constituent=' + id} catalog={catalog} />
          </section>
        </>
      )}
    </Load>
  )
}
