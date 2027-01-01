import { useEffect, useEffectEvent, useState } from 'react'
import Mail from './Mail'
import Intelligence from './Intelligence'
import Community from './Community'
import { LetterLog } from './Letters'
import { confirmLetterExit } from './letterNavigation'
import Messages, { MessageCount } from './Messages'
import Followups from './Followups'
import Evaluation from './Evaluation'
import { api, all } from './api'
import { Form, Load, ErrorBox } from './ui'
import { go, msg, label } from './helpers'
import type { Session, Ref, Catalog, Context } from './types'
import { Directory, People } from './Directory'
import { Profile, Register } from './People'
import { Intake, Workspace } from './Cases'
import { Team } from './Team'
import { TaskDirectory } from './Tasks'

const icons = {
  Dashboard: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  Cases: 'M2 7V5h8l2 3h10v12H2z M2 11h20',
  Intelligence: 'M16 16l6 6 M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0 M6 12v-2 M10 12V6 M14 12V8',
  Community: 'M3 21V8l6-4v17m0-10 6-4 6 4v10M1 21h22M5 12h1m-1 4h1m7-2h4m-4 3h4',
  Letters: 'M5 2h10l4 4v16H5z M8 9h8M8 13h8M8 17h5',
  Mail: 'M2 5h20v14H2z M2 5l10 8 10-8',
  Messages: 'M3 4h18v13H9l-6 4z M7 9h10 M7 13h6',
  'Follow-ups': 'M21 12a9 9 0 1 1-9-9 9 9 0 0 1 9 9 M12 7v5l4 2',
  Tasks: 'M4 3h16v18H4z M7 9l2 2 4-5 M7 16h10',
  Constituents:
    'M15 21v-2a6 6 0 0 0-12 0v2 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M16 4q6 3 0 7 M17 14q5 1 5 7',
}
function Brand() {
  return (
    <div className="brand">
      <svg width="38" height="38" viewBox="0 0 40 40" aria-hidden="true">
        <path
          fill="currentColor"
          d="M2 13 20 3l18 10v3H2zM5 19h5v13H5zm12 0h6v13h-6zm13 0h5v13h-5zM2 35h36v3H2z"
        />
      </svg>
      <span>
        Constituent
        <br />
        Services
      </span>
    </div>
  )
}

function Login({ signIn, notice }: { signIn: (s: Session) => void; notice: string }) {
  return (
    <main className="login">
      <section>
        <Brand />
        <div>
          <div className="eyebrow">Office workspace</div>
          <h1>
            Constituent
            <br />
            case management
          </h1>
        </div>
        <svg className="sky" viewBox="0 0 660 330" aria-hidden="true">
          <circle cx="450" cy="107" r="75" fill="#f2bf76" />
          <path
            fill="#25616c"
            d="M0 230V98h48v60h35V64h15V46h35v18h10v148h30V119h50v56h40V92h38v92h30v-48h64v40h31v-30h20v-18h20v18h20v78h29V85h12V68h22v17h14v104h54v-35h53v176H0Z"
          />
          <path
            fill="#103846"
            d="M0 330V167h56v31h46v34h39v-38h39v-45h24v-12h14v12h17v70h45v-49h45v87h78v-27h80v-45h66v32h111v113Z"
          />
          <g stroke="#91c9bd" fill="none" strokeWidth="3">
            <path d="M0 271Q130 265 249 104Q397 340 571 104Q615 186 660 193M0 279 660 249M0 287 660 257" />
            {[249, 571].map((x) => (
              <path key={x} strokeWidth="8" d={'M' + x + ' 330V90'} />
            ))}
            {Array.from({ length: 11 }, (_, i) => (
              <path
                key={i}
                d={
                  'M' +
                  (270 + i * 27) +
                  ' ' +
                  (132 + 88 * Math.sin(((i + 0.4) * Math.PI) / 11)) +
                  'V' +
                  (267 - i * 1.25)
                }
              />
            ))}
          </g>
        </svg>
      </section>
      <article>
        <div>
          <div className="eyebrow">Staff access</div>
          <h1>Sign in</h1>
          <p>Use your office account to continue.</p>
          {notice && <ErrorBox text={notice} />}
          <Form
            submit="Sign in"
            save={async (fields) => {
              try {
                signIn(await api<Session>('session/', fields))
              } catch (e) {
                await api('session/')
                throw e
              }
            }}
          >
            <label>
              Username
              <input name="username" autoComplete="username" required />
            </label>
            <label>
              Password
              <input name="password" autoComplete="current-password" type="password" required />
            </label>
          </Form>
          <small>Local workspace · Fictional data only</small>
        </div>
      </article>
    </main>
  )
}
async function catalog(): Promise<Catalog> {
  const [agencies, categories, staff] = await Promise.all(
    ['agencies/', 'categories/', 'staff/'].map((path) => all<Ref>(path)),
  )
  return { agencies, categories, staff }
}
function Page({ path, ctx }: { path: string; ctx: Context }) {
  const [area, id] = path.split('/')
  if (area === 'letters') return <LetterLog />
  if (area === 'messages') return <Messages ctx={ctx} id={id} />
  if (area === 'follow-ups') return <Followups id={id} />
  if (area === 'mail')
    return ctx.user.staff ? (
      <Mail id={id} agencies={ctx.catalog.agencies} />
    ) : (
      <p>A staff profile is required to use simulated mail.</p>
    )
  if (area === 'tasks') return <TaskDirectory {...ctx} />
  if (area === 'cases' && id === 'new') return <Intake {...ctx} />
  if (area === 'constituents' && id === 'new') return <Register />
  if (id && /^\d+$/.test(id)) {
    if (area === 'cases') return <Workspace {...ctx} id={id} />
    if (area === 'constituents') return <Profile {...ctx} id={id} />
  }
  if (area === 'constituents') return <People />
  return <Directory {...ctx} dashboard={area !== 'cases'} />
}

export default function App() {
  const [user, setUser] = useState<Session>()
  const [notice, setNotice] = useState('')
  const [search, setSearch] = useState<Record<string, string>>({})
  const [path, setPath] = useState(location.hash.slice(1))
  const [revision, refresh] = useState(0)
  const applySession = useEffectEvent((s: Session) => {
    if (user?.role !== s.role || user?.staff !== s.staff || user?.name !== s.name) setSearch({})
    if (user?.role && !s.role) setNotice('Your session ended. Sign in again.')
    else if (s.role) setNotice('')
    setUser(s)
  })
  useEffect(() => {
    let active = true
    const route = (event: HashChangeEvent) => {
      if (!confirmLetterExit()) {
        history.replaceState(history.state, '', event.oldURL)
        return
      }
      setPath(location.hash.slice(1))
      window.scrollTo(0, 0)
    }
    const check = (s: Session) => {
      if (!active) return
      applySession(s)
    }
    const event = (e: Event) => check((e as CustomEvent<Session>).detail)
    const sync = () =>
      api<Session>('session/')
        .then(check)
        .catch((e) => {
          if (active) setNotice(msg(e))
        })
    void sync()
    window.addEventListener('hashchange', route)
    window.addEventListener('session-check', event)
    window.addEventListener('focus', sync)
    return () => {
      active = false
      window.removeEventListener('hashchange', route)
      window.removeEventListener('session-check', event)
      window.removeEventListener('focus', sync)
    }
  }, [])
  if (!user)
    return (
      <main className="boot">
        {notice ? (
          <>
            <ErrorBox text={notice} />
            <button onClick={() => location.reload()}>Retry</button>
          </>
        ) : (
          'Connecting to the office…'
        )}
      </main>
    )
  if (!user.role)
    return (
      <Login
        notice={notice}
        signIn={(s) => {
          setNotice('')
          setUser(s)
        }}
      />
    )
  const area = path.split('/')[0] || 'dashboard'
  const logout = async () => {
    if (!confirmLetterExit()) return
    try {
      await api('session/', undefined, 'DELETE')
      setNotice('')
      go('dashboard')
      setSearch({})
      setUser(undefined)
      setUser(await api<Session>('session/'))
    } catch (e) {
      setNotice(msg(e))
    }
  }
  return (
    <div className="shell">
      <aside>
        <Brand />
        <nav aria-label="Main">
          {(Object.keys(icons) as (keyof typeof icons)[])
            .filter((title) => title !== 'Mail' || user.staff)
            .map((title) => (
              <a
                key={title}
                aria-current={
                  !path.startsWith('cases/team') && area === title.toLowerCase()
                    ? 'page'
                    : undefined
                }
                href={'#' + title.toLowerCase()}
              >
                <svg
                  viewBox="0 0 24 24"
                  width="19"
                  height="19"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  fill="none"
                >
                  <path d={icons[title]} />
                </svg>
                {title === 'Letters' ? 'TKL Log' : title === 'Intelligence' ? 'Case Intelligence' : title === 'Community' ? 'Community Issues' : title}
                {title === 'Messages' && user.staff && <MessageCount key={user.staff} path={path} />}
              </a>
            ))}
          {user.role !== 'liaison' && (
            <a href="#cases/team" aria-current={path.startsWith('cases/team') ? 'page' : undefined}>
              Team assignments
            </a>
          )}
          {user.role !== 'liaison' && (
            <a href="#staff" aria-current={area === 'staff' ? 'page' : undefined}>
              Staff
            </a>
          )}
          {user.lab && (
            <a href="#lab" aria-current={area === 'lab' ? 'page' : undefined}>
              Evaluation Lab
            </a>
          )}
        </nav>
        <small>
          Local workspace
          <br />
          Fictional data only
        </small>
      </aside>
      <div className="body">
        <header>
          <strong>
            {label(area)}
            {path.includes('/')
              ? '  /  ' +
                (path.endsWith('new') ? 'New' : path.endsWith('team') ? 'Assignments' : 'Record')
              : ''}
          </strong>
          <details>
            <summary>
              <b>{user.name.slice(0, 1).toUpperCase()}</b>
              <span>
                {user.name}
                <small>{label(user.role)}</small>
              </span>
              ⌄
            </summary>
            <button onClick={logout}>Sign out</button>
          </details>
        </header>
        <main key={[user.name, user.role, user.staff].join(':')}>
          {notice && <ErrorBox text={notice} />}
          {area === 'community' ? <Community/> : area === 'intelligence' ? (
            <Intelligence search={search} submit={setSearch} />
          ) : area === 'lab' && user.lab ? (
            <Evaluation />
          ) : area === 'staff' && user.role !== 'liaison' ? (
            <Team key={revision} user={user} changed={() => refresh((n) => n + 1)} />
          ) : (
            <Load url="catalog" load={catalog}>
              {(data) => (
                <Page
                  key={area === 'mail' && Number(path.split('/')[1]) > 0 ? 'mail' : path}
                  path={path}
                  ctx={{ user, catalog: data }}
                />
              )}
            </Load>
          )}
        </main>
      </div>
    </div>
  )
}
