import { chromium } from 'playwright-core'
import { createServer } from 'vite'
import assert from 'node:assert/strict'

const target = process.env.TEST_ORIGIN
if (!target || !process.env.TEST_PASSWORD) throw Error('Run with manage.py test browser_check')
const server = await createServer({
  server: { port: 5193, strictPort: true, proxy: { '/api': { target, changeOrigin: false } } },
})
await server.listen()
let browser
try {
  browser = await chromium.launch({ channel: 'msedge', headless: true })
  const context = await browser.newContext({ viewport: { width: 1440, height: 940 } })
  const page = await context.newPage()
  page.setDefaultTimeout(7000)
  const errors = []
  page.on('response', (r) => {
    if (r.status() >= 400) console.log(r.status(), r.url())
  })
  page.on('pageerror', (e) => errors.push(e.message))
  const btn = (name) => page.getByRole('button', { name, exact: true })
  const field = (name) =>
    page.getByLabel(name, { exact: true }).or(page.getByRole('combobox', { name, exact: true }))
  const link = (name) => page.getByRole('link', { name, exact: true })
  const see = async (text) => page.getByText(text, { exact: true }).first().waitFor()
  const signIn = async (name) => {
    await field('Username').fill(name)
    await field('Password').fill(process.env.TEST_PASSWORD)
    await btn('Sign in').click()
    await page.locator('nav').waitFor()
  }
  const logout = async () => {
    await page.locator('summary').click()
    await btn('Sign out').click()
    await field('Username').waitFor()
  }
  await page.goto('http://127.0.0.1:5193/')
  await field('Username').waitFor()
  const capture = async (name) => {
    if (process.env.UI_PREVIEW) await page.screenshot({ path: 'node_modules/' + name + '.png' })
  }
  await capture('signin')
  await field('Username').fill('Robin')
  await field('Password').fill('incorrect')
  await btn('Sign in').click()
  await page.getByRole('alert').waitFor()
  await signIn('Robin')
  await see('My dashboard')
  await page.reload()
  await see('My dashboard')
  console.log('Login, invalid credentials and persistence passed')
  await link('Constituents').click()
  await link('+ Register constituent').click()
  await field('First name').fill('Birch')
  await field('Last name').fill('Example')
  await field('Preferred language').fill('English')
  await btn('Register constituent').click()
  await btn('+ Add contact').click()
  await field('Contact type').selectOption('email')
  await field('Phone number or email').fill('invalid')
  await btn('Save contact').click()
  await page.getByRole('alert').waitFor()
  await field('Phone number or email').fill('birch@example.org')
  await btn('Save contact').click()
  await see('birch@example.org')
  await btn('Edit contact').click()
  await field('Phone number or email').fill('birch2@example.org')
  await btn('Save contact').click()
  await see('birch2@example.org')
  await btn('+ Add address').click()
  for (const [k, v] of Object.entries({
    'Street address': '2 Fable Lane',
    City: 'Demo',
    State: 'NY',
    'Postal code': '00000',
    'Valid from': '2026-01-01',
  }))
    await field(k).fill(v)
  await btn('Save address').click()
  await btn('Edit address').click()
  await field('City').fill('Fable Bay')
  await btn('Save address').click()
  await see('2 Fable Lane, Fable Bay, NY, 00000')
  await link('Constituents').click()
  await field('Name, email or phone').fill('birch2@example.org')
  await btn('Search').click()
  await link('Birch Example').click()
  await link('+ New case').click()
  await field('Case title').fill('Footbridge railing')
  await field('Category').selectOption({ index: 1 })
  await field('Priority').selectOption('high')
  await field('Description').fill('Loose rail on fictional path.')
  await field('Fable Bay Lighting Office').selectOption('lead')
  assert.equal(await field('Assign to').count(), 0)
  await btn('Create case').click()
  await btn('Open case').click()
  await field('Reason').fill('Inspection requested')
  await btn('Confirm open').click()
  await see('Case status updated.')
  const record = page.url()
  await link('Cases').click()
  await field('Status').selectOption('closed')
  await see('No cases found.')
  await field('Status').selectOption('open')
  await field('Priority').selectOption('high')
  await field('Agency').selectOption({ label: 'Fable Bay Lighting Office' })
  await field('Sort cases').selectOption('title')
  await link('Footbridge railing').click()
  await btn('+ Add activity').click()
  await field('Summary').fill('Called the inspection desk')
  await btn('Save activity').click()
  await see('Called the inspection desk')
  console.log(
    'Registration, contact validation, edits, search, intake, filters and activity passed',
  )
  await btn('Close case').click()
  await field('Reason').fill('Crew repaired railing')
  await btn('Confirm close').click()
  assert.equal(await field('Closure outcome').evaluate((el) => el.validity.valueMissing), true)
  await field('Closure outcome').selectOption('resolved')
  await btn('Confirm close').click()
  await see('Closed · Resolved')
  await btn('Reopen case').click()
  await field('Reason').fill('Second loose rail')
  await btn('Confirm reopen').click()
  await see('Second loose rail')
  await capture('workspace')
  await logout()
  await signIn('Sage')
  await link('Team assignments').click()
  await btn('Next').click()
  await link('DEMO-001').waitFor()
  await btn('Previous').click()
  await field('Case number or title').fill('Footbridge')
  await btn('Search').click()
  await see('1 record')
  await link('Footbridge railing').click()
  for (const [button, person] of [
    ['Assign', 'Robin'],
    ['Reassign', 'Quinn'],
  ]) {
    await btn(button).click()
    await field('Assign to').selectOption({ label: person })
    await field('Assignment reason').fill('Coverage by ' + person)
    await btn('Confirm assign').click()
    await see('Coverage by ' + person)
  }
  await link('Cases').click()
  await link('+ New case').click()
  await btn('Register new constituent').click()
  await field('First name').fill('Alder')
  await field('Last name').fill('Example')
  await field('Preferred language').fill('Spanish')
  await btn('Register constituent').click()
  await btn('Change').waitFor()
  await field('Case title').fill('Sample crosswalk')
  await field('Category').selectOption({ index: 1 })
  await field('Description').fill('Paint worn away.')
  await field('Assign to').selectOption({ label: 'Sage' })
  await field('Assignment reason').fill('Supervisor review')
  await btn('Create case').click()
  await see('Supervisor review')
  console.log('Pagination, case search, inline registration and initial assignment passed')
  await logout()
  await signIn('Robin')
  await page.goto(record)
  await page.getByText(/Record or page unavailable/).waitFor()
  await logout()
  await signIn('Quinn')
  await link('Footbridge railing').click()
  await see('Closed · Resolved')
  assert.equal(await btn('Reassign').count(), 0)
  await link('Dashboard').click()
  await link('Footbridge railing').waitFor()
  await capture('dashboard')
  await page.setViewportSize({ width: 390, height: 844 })
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await context.clearCookies()
  await link('Cases').click()
  await field('Username').waitFor()
  await see('Your session ended. Sign in again.')
  assert.deepEqual(errors, [])
  console.log(
    'Closure, reopening, history, transfer, access revocation, responsive dashboard, expiry and logout passed',
  )
} catch (e) {
  const p = browser?.contexts()[0]?.pages()[0]
  if (p) console.log((await p.locator('body').innerText()).slice(0, 900))
  throw e
} finally {
  await browser?.close()
  await server.close()
}
