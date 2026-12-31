# Local REST API

Use fictional data only. Start both servers as described in the [README](../README.md).
Send JSON to relative URLs under `/api/` including the trailing slash. See the
[OpenAPI 3.0 snapshot](openapi.json) for fields and response shapes. Refresh
the snapshot when changing endpoints. It is static and does not enforce permissions.

## Sessions

1. GET `/api/session/` returns `{"role":null,"name":"","staff":null,"csrfToken":"<token>"}` before login.
   On login, name is the account display name and staff is the linked profile ID or null.
   Keep cookies and send the token in the `X-CSRFToken` header for all writes.
2. POST `/api/session/` with username and password. Save the replacement token
   returned after sign-in. Django rotates it on login. A successful response
   includes the highest effective role. Let the browser manage the HttpOnly session
   cookie. Keep credentials and session data out of logs and local storage.
3. DELETE `/api/session/` signs out and returns 204. Bootstrap again before login.
   The session is shared with Django Admin on the same host.

GET `/api/health/` remains public. Other resources require an active Django user
with an API role. Django superusers have administrator access. Membership in
multiple groups grants the highest role below. Django Admin permissions are
separate. Do not grant Admin access to bypass these restrictions.

| Role | Record scope | Additional permissions |
| --- | --- | --- |
| liaison | Currently owned cases and cases they created that have no active owner | Register people, create cases, edit accessible data, change status, add activities and manage agency links |
| supervisor | All cases and constituents | All liaison operations plus assignment and transfer |
| administrator | All cases and constituents | All supervisor operations plus create and edit agencies and categories |

A liaison can access constituents linked to a visible case and their own
API registrations with no cases. A transfer revokes access through that case.
A person shared with another visible case remains accessible, including shared
contacts and addresses. Other cases for that person stay hidden. Existing
unlinked people without creator data require supervisor or administrator access.
All roles can read reference data and active staff profiles. Use the team
endpoint for ordinary accounts and Django Admin for privileged Django accounts.
Only active accounts with a role and
StaffProfile can receive assignments. The disabled seed accounts cannot.

## Routes

Every collection below supports GET for the list and GET with `{id}/` appended
for one item. POST creates on the collection. PATCH updates on the detail URL.
There is no generic PUT or record deletion.

| Path under /api/ | Writes | Query parameters |
| --- | --- | --- |
| constituents/ | POST, PATCH | search by first, last or preferred name, email or phone |
| contacts/ | POST, PATCH | constituent |
| addresses/ | POST, PATCH | constituent |
| cases/ | POST, PATCH | search by number or title, status, priority, category, agency, staff, constituent, ordering |
| activities/ | POST only | case |
| case-agencies/ | POST only | case |
| ownerships/ | read only | case |
| status-events/ | read only | case |
| categories/ | administrator POST, PATCH | |
| agencies/ | administrator POST, PATCH | |
| staff/ | read only | |

List responses contain count, next, previous and results. Use `?page=2` for
the next 25 items. Cases sort by newest opening, people by surname then first
name, reference lists by name, and history by newest event. IDs break ties.
Use numeric IDs for relationships. Agency and staff filters consider active
links only. The staff filter takes a profile ID. Example query
`/api/cases/?search=bench&priority=high&status=open&category=2&agency=3&staff=4`.
Search matches substrings in stored values, including phone punctuation.

| Operation | Method and path under /api/ | Example body or query |
| --- | --- | --- |
| Assign or transfer | POST cases/{id}/assign/ | `{"staff":4,"reason":"District coverage"}` |
| Open a new case | POST cases/{id}/open/ | `{"reason":"Investigation started"}` |
| Close new or open case | POST cases/{id}/close/ | `{"reason":"Crew confirmed repair","outcome":"resolved","outcome_evidence_note":"Example inspection report"}` |
| Reopen closed case | POST cases/{id}/reopen/ | `{"reason":"Damage returned"}` |
| View history | GET cases/{id}/history/ | `?type=status` (default), ownership, activities or agencies |
| Link agency | POST case-agencies/ | `{"case":7,"agency":3,"relationship_type":"lead"}` |
| End link | POST case-agencies/{id}/end/ | `{}` using the link ID |
| Record activity | POST activities/ | `{"case":7,"activity_type":"attempted_contact","direction":"outbound","contact_result":"not_reached","summary":"No answer"}` |

Sort cases with `ordering=title`, `case_number`, `opened_at` or `updated_at`.
Prefix with a minus sign for descending order. The default is `-opened_at`.

New cases are unassigned by default. POST can include
`"links":[{"agency":3,"relationship_type":"lead"}]` and, for supervisors
and administrators, `"assignment":{"staff":4,"reason":"District coverage"}`.
These fields are creation-only. A validation failure rolls back the case,
its initial event, links and assignment together.
PATCH can change title, category, description,
priority and issue_location. Parent links cannot be moved by PATCH.
Status events are authoritative. The API rejects manually entered status_change
activities and sets the actor from the session. Closure outcomes are resolved,
partially_resolved, referred, unresolved and withdrawn. Reopening retains all
earlier outcomes. Each assignment ends the previous ownership atomically.

Example POST to `/api/cases/` using fictional IDs from accessible records

```json
{"primary_constituent":5,"category":2,"title":"Broken bench","description":"Loose seat at Fable Park"}
```

Example 201 response

```json
{
  "id":7, "case_number":"CS-17CA3F104C82", "primary_constituent":5,
  "category":2, "title":"Broken bench", "description":"Loose seat at Fable Park",
  "issue_location":"", "priority":"medium", "status":"new",
  "opened_at":"2026-12-01T14:00:00Z", "closed_at":null,
  "updated_at":"2026-12-01T14:00:00Z", "agencies":[], "owner":null
}
```

Reads, updates and transitions return 200. Creation and assignment return 201.
Invalid input returns 400, for example `{"reason":["This field is required."]}`.
Session authentication returns 403 for missing sessions, failed CSRF or role
denials. Out-of-scope detail URLs return 404. Inaccessible relationship IDs
produce 400. Unsupported methods return 405.

## Manual PowerShell check

Use a fictional local superuser with the seeded database. The credential
prompt keeps the password out of shell history. This creates one fictional
constituent and case. Run from a fresh PowerShell window.

```powershell
$base = 'http://127.0.0.1:5173/api'
$initial = Invoke-RestMethod "$base/session/" -SessionVariable cookies
$credential = Get-Credential -Message 'Local fictional Django account'
$headers = @{ 'X-CSRFToken' = $initial.csrfToken }
$login = @{ username = $credential.UserName; password = $credential.GetNetworkCredential().Password }
$auth = Invoke-RestMethod "$base/session/" -Method Post -Headers $headers -WebSession $cookies -Body $login
Remove-Variable login,credential
$headers['X-CSRFToken'] = $auth.csrfToken
$write = @{ Method = 'Post'; Headers = $headers; WebSession = $cookies; ContentType = 'application/json' }
$person = Invoke-RestMethod "$base/constituents/" @write -Body '{"first_name":"Aster","last_name":"Example","preferred_language":"English"}'
$category = (Invoke-RestMethod "$base/categories/" -WebSession $cookies).results | Where-Object is_active | Select-Object -First 1
$body = @{ primary_constituent = $person.id; category = $category.id; title = 'Broken bench'; description = 'Loose seat at Fable Park' } | ConvertTo-Json
$case = Invoke-RestMethod "$base/cases/" @write -Body $body
$url = "$base/cases/$($case.id)"
Invoke-RestMethod "$url/close/" @write -Body '{"reason":"Resident withdrew request","outcome":"withdrawn"}'
Invoke-RestMethod "$url/reopen/" @write -Body '{"reason":"New report"}'
(Invoke-RestMethod "$url/history/" -WebSession $cookies).results
Invoke-RestMethod "$base/session/" -Method Delete -Headers $headers -WebSession $cookies
```

Expect Open, Closed and New in descending order. Repeat the history GET after
logout to verify 403. For direct testing change the port to 8000 and start
with a new session. For a transfer check, assign the case to a different
liaison as supervisor, then verify the former owner receives 404 for that case.

## Phase 4A workflow API

All paths below are under `/api/`. Collections support paginated GET, detail
GET by ID and POST for creation. Team and shifts also accept detail PATCH.
No new resource supports DELETE. Actions use POST, return 200 and accept
only the documented changes. Use the existing session and CSRF headers.

| Collection | Creation fields | Query parameters |
| --- | --- | --- |
| team/ | username, password, first_name, last_name, display_title, role, optional timezone and is_active | search by name or title |
| shifts/ | staff, starts_at, ends_at, available_minutes | staff |
| tasks/ | case, staff, title, task_type, due_at, estimated_minutes, optional instructions, actionable_at, hard_deadline and dependency | case, staff, status, task_type, due, overdue, search |
| dependencies/ | case, party, description, agency for agency responses | case |
| reviews/ | case, assessment, next_action | case |
| flags/ | case, flag_type, reason | case |

Supervisors and administrators can view team and shift data. Only administrators
can write them. The team response includes assigned_cases, outstanding_tasks,
role and is_active. Username is visible to administrators only. Passwords are
write-only and validated by Django. PATCH cannot change credentials, your own
role or activation, or Django Admin accounts. Shift ownership cannot change.
Use ISO timestamps with offsets. Capacity is minutes of casework in that shift.

Case workflow records follow case visibility. A liaison can only assign tasks
to themselves and act on their own tasks. Managers can reassign to active staff
who can access the case. Completion, deferral, review and flag changes require
a linked staff profile. The server supplies actor identities and timestamps.

Example POST to `tasks/` using fictional IDs

```json
{
  "case":7, "staff":4, "task_type":"agency_follow_up", "title":"Check repair report",
  "estimated_minutes":20, "actionable_at":"2035-01-02T13:00:00Z",
  "due_at":"2035-01-03T18:00:00Z", "hard_deadline":"2035-01-05T20:00:00Z"
}
```

Task responses include case_number, dependency_id, overdue and deferrals.
Status accepts pending, in_progress, completed, cancelled or the combined
filter active. Use `?due=2035-01-03&overdue=true` for overdue tasks due on a
specific UTC date. Search matches task title, instructions, case number or
case title. See [OpenAPI](openapi.json) for enumerated task types.

| Action | Example body |
| --- | --- |
| tasks/{id}/start/ or complete/ | `{}` |
| tasks/{id}/cancel/ | `{"reason":"Duplicate request"}` |
| tasks/{id}/defer/ | `{"revised_due":"2035-01-04T18:00:00Z","reason":"Inspection moved"}` |
| tasks/{id}/reassign/ | `{"staff":8}` |
| dependencies/{id}/resolve/ | `{"resolution_notes":"Report received"}` |
| flags/{id}/remove/ | `{"reason":"Monitoring ended"}` |

Start and completion require the earliest actionable instant to have passed.
Only pending tasks can start. Terminal tasks are immutable. Case closure
returns 400 until each outstanding task has been completed or cancelled.
Dependency parties are agency, constituent, staff and third_party.
Flags use cm_referral or cm_monitoring. Resolving a dependency leaves its
tasks intact. A case review task does not substitute for POST to reviews/.

## CARE

Session authentication, role checks and the CSRF rules above also cover CARE.
Queues are recalculated on request using one server timestamp. Responses are
unpaginated. No GET changes work records.

| Method and path under /api/ | Scope and result |
| --- | --- |
| GET care/daily/ | Current profile's ranked items, totals, local day boundary and display settings. A missing profile returns null totals. Supervisors and administrators may specify ?staff=4. |
| GET care/cases/{id}/ | Accessible case clocks and recommended actions, empty for closed cases. Out-of-scope case IDs return 404. |
| GET care/workload/ | Supervisor or administrator only. Per-profile totals and recommendations requiring coverage, including work without a profile. |
| POST care/cases/{id}/acknowledge/ | Submit the exact item key as `{"key":"<current key>"}`. Idempotent for the same user and recommendation. A changed or unavailable key returns 400. |
| PATCH care/preferences/ | Persist `{"insights":false}` for the signed-in user. Returns effective insights and allowed. |
| GET care/policy/ | Administrator only. Current settings, version ID and publication timestamp. |
| POST care/policy/ | Administrator only. Publish a new version with overrides such as `{"low_days":12,"aging_percent":25}`. Returns 201. |

A daily item contains case and optional task identifiers, an action, operational
title, primary reason, factors, estimated minutes, due instant, risk by deadline
kind, coverage and acknowledgement state. Bucket is selected, overflow or
blocked. With diagnostics available, version, policy, concept, tier and clock
explain the decision. Clock source can be null. Baseline is the fallback
instant, not evidence of communication. See [CARE](care.md).

Task POST now accepts `"commitment":true` for an explicit staff promise tied
to due_at. Existing tasks default to false. Defer actual tasks through the
existing defer endpoint. Derived recommendations have no synthetic task ID.

Activity POST accepts optional evidence and dependency. For an outstanding
agency dependency on the same case, record an inbound response as follows.

```json
{"case":7,"activity_type":"agency_update","direction":"inbound","dependency":9,"evidence":"response","summary":"Inspection report received"}
```

For outreach, use outbound staff_action, agency_update or sent_correspondence
with evidence outreach and the dependency ID. For responses, inbound
received_correspondence is also valid. For constituent updates, use outbound
constituent_update or sent_correspondence, no dependency, and evidence
confirmed with contact_result reached, or proxy for unverified delivery.
A failed attempt cannot be used as evidence. Unclassified activities remain
valid and do not change these clocks.

## Evaluation Lab

Django session and CSRF rules apply. The session response contains `lab`,
true only for administrators when the Lab is enabled. Disabled routes return
404 to signed-in users. Unauthorized users cannot retrieve artifacts.

| Request | Result |
| --- | --- |
| GET /api/lab/ | Preset configurations, field labels and limits, saved experiment index |
| POST /api/lab/ | Validate and execute a bounded paired experiment, persist and return the synthetic artifact with ID (201) |
| GET /api/lab/{id}/ | Load a recorded experiment without simulation |
| GET /api/lab/{id}/?export=json | Download full recorded inputs and outputs |
| GET /api/lab/{id}/?export=csv | Download a summary metric row per seed and algorithm |

For example, POST the following with a valid CSRF token.

```json
{"scenario":"surge","days":21,"seed":4100,"runs":3,"policies":["CARE","FIFO","Static","EDF"]}
```

Missing fields use the scenario defaults. Unknown or excessive inputs return
400. A second simultaneous run in one server process returns 429. Oversized
experiments can use the [local runner](care-evaluation.md). The result contains
config, scenario, start, versions, parameters, summary and runs. Each run
stores the common external events and policy-specific metrics, priorities,
worker statistics, timeline and case histories. The web client computes
display differences, summary text and SVG downloads from these data.
