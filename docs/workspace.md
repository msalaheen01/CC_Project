# Staff workspace

Follow the [README](../README.md) to migrate, seed and start both servers.
Use fictional data throughout. The application does not create credentials.
Sign in at http://127.0.0.1:5173/ with an active Django account in an API
group or a local superuser. Create a StaffProfile in Admin for each owner.
Demo staff are disabled. A supervisor can find DEMO-001 in Cases and reassign
it to an active staff member for a dashboard walkthrough.

## Daily workflows

- **Dashboard** shows current assignments to your own profile. Select Open,
  New, Closed or High priority to filter the table. Select the same count again
  to clear it. High priority includes all statuses and overlaps the other counts.
  Unassigned cases appear in Cases when the API grants access.
- **Constituents** searches names and stored email or phone values. Submit the
  search with Enter. Open a profile to edit names, language, contacts and
  addresses or review visible associated cases. End an old address with Valid
  until and add a new row to keep the previous address.
- **Cases** combines title or case-number search with filters and sorting
  across the full result set. Tables show up to 25 results per page. Select
  a case number or title to enter its workspace.
- **New case** starts from a profile or from the case list. Search before
  registering someone new. Registration saves the person immediately, even
  if you cancel case intake later. Choose agency roles as needed. Supervisors
  and administrators can assign an owner with a reason. Case creation,
  agency links and initial assignment commit together.
  Liaisons with a staff profile can choose **Assign to me** or an active liaison
  during intake or on an unassigned case they created. Use **Reassign** on an
  owned case to transfer it to another liaison. Enter a reason for each change.
  A peer transfer returns you to Cases and ends your access to that record.
- **Case workspace** shows the issue, linked constituent, current agencies and
  staff, and newest activity first. Add activity records the current time.
  Contact results are optional. Status and ownership histories are separate.
  Closing requires a selected outcome and reason. Reopening requires a reason
  and keeps the original closure in history.
- **Team assignments** gives supervisors and administrators a directory for
  opening cases and assigning or transferring them. Transfer can immediately
  remove the former owner's access. The server checks every request.
- **Account menu** in the upper right signs out. The session is shared with
  Django Admin. Expiry is detected on a failed protected request or window
  focus. Unsaved edits are lost on sign-out, expiry, navigation or refresh.

## Implementation and limits

Hash routes allow direct links and browser navigation without server rewrites.
The React shell renders protected pages only after session bootstrap.
The client uses relative API URLs and keeps the CSRF token in memory.
The API supplies role, display name and profile ID. No case data or passwords
are written to browser storage by the application.

The case directory uses server-side pagination, ordering and filtering.
Dashboard counts use the API's filtered totals. Catalogs load at sign-in,
so refresh after reference data or staff changes. Profile details and
ownership and status histories load all pages. Consider incremental loading
for unusually long histories. Timestamps use the browser's local time zone.
Accounts without a staff profile can browse accessible records but have no
personal assignment totals. Reference data and Django Admin accounts remain
in Django Admin.

## Staff and workflows

Administrators create accounts in Staff. Supervisors can inspect schedules
and counts. Click either count to see assigned cases or unfinished tasks.
Deactivation preserves work and displays a reassignment warning. Transfer
the case first if the new task assignee needs access. Active tasks assigned
to the outgoing owner follow the case. Separately delegated tasks stay with
their assignees. Review these individually and use Reassign task as needed.
Closure requires finishing or cancelling active tasks and explicitly
confirming any agency obligations that will remain outstanding.
Enter individual shifts in browser local time. Leave days off empty or edit
capacity to zero for absences. Calendar deadlines remain unchanged.

Open Tasks to filter by status, type, assignee, numeric case ID, UTC due date
or overdue state. Select a task title to open its case. In the workspace,
record expected responses under Dependencies. Link a task when creating it.
Complete or cancel each pending or in-progress task before closing a case.
Only Reviews records a meaningful review. CM flags remain separate from
priority. Their application and removal histories stay visible in CM flags.

## Verification

The [browser suite](../frontend/browser-check.mjs) runs through a test Vite
proxy against a temporary Django database. The test creates fictional users
with an ephemeral password and calls the existing seed command. Edge is
required only for this suite. See the README for the command.

Verified in headless Edge at desktop size with liaison and supervisor roles:

- Failed and successful login, persistence across reload, logout and session
  expiry simulated by clearing cookies.
- Registration from the directory and intake, invalid and corrected email,
  contact and address editing, and constituent search by email.
- Case creation, agency association, search, filters, sort selection, pagination,
  navigation, activity recording, required closure outcome and reopening.
- Initial assignment, peer transfer, revoked access, restricted liaison controls and
  the new owner's dashboard. A narrow dashboard check at 390 pixels verified
  that the document did not overflow horizontally.

Backend tests cover additional permission rules, sorting and rollback.
Edge also covered administrator account creation, role editing, deactivation,
shift creation and absence adjustment, tasks, deferral, cancellation, completion,
dependencies, reviews and flag removal. Other browsers, full mobile workflows,
screen-reader behavior and concurrent multi-user load have not been verified.
