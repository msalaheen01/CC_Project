# Phase 5D · Integrated reliability audit

**Recommendation — ready for project owner review of the fictional prototype.**
All 15 scenarios ran. No known critical or high defect remains unaddressed
in the tested paths. The broader correction of shared correspondence remains
blocked by design. This audit demonstrates behavior under specified synthetic
conditions. It does not establish real-world effectiveness, elimination of
neglect, production capacity or compliance.

[Starting point and plan](plan.md) · [Owner walkthrough](walkthrough.md) ·
[Browser evidence and measurements](evidence.md)

## Results after remediation

Each row describes the setup and operation, expected invariant and observed
outcome. API scenarios run in fresh test data in
[the integration suite](../../backend/api/test_phase5d.py). D10, D12 and
D13 also use the [isolated process runner](../../backend/phase5d.py).
The browser column identifies the supporting run. A dash means API or
process evidence only.

| ID | Setup, action and expected result | Actual observation | Browser | Result |
|---|---|---|---|---|
| D01 | Create resident and case, assign, open, confirm inquiry, review agency resolution, then close with evidence. No automatic closure or review. | Two activities carried outreach and response evidence. One owner, one resolved window, unchanged review and constituent sources. Closure retained the staff evidence note. | Audit | Pass |
| D02 | Send Friday, cross the weekend and midnight, send again Monday. Open reminders, acknowledge receipt and defer a separate task. | Dec 4 outreach due Dec 11. At 04:00 UTC Dec 12 still due today in New York, at 05:00 overdue. Dec 14 follow-up due Dec 21. After 19 days the open window persisted on repeated reads. Deferral retained the previous task due time. | Existing repeat send | Pass |
| D03 | Assign a high-priority case on Tuesday to a Mon/Wed/Thu liaison. Expect off-hours receipt and supervisor visibility. | Tuesday off duty, first expected shift Wednesday 15:00 UTC. Summary showed pending until the recipient acknowledged. Supervisor saw urgent coverage. | Audit | Pass |
| D04 | Classify a document request. Approve twice, verify source and complete the task. | One pending document task linked to the same dependency. Replay rejected, original reply accessible, completion left inquiry open and constituent clock unchanged. | Audit | Pass |
| D05 | Contact two agencies, accept only the second agency's resolution. | Both original deadlines matched their sent times. First dependency and window stayed open and visible to CARE. Case stayed open. | — | Pass |
| D06 | Cover a zero-capacity absence with active task, correspondence and outstanding window. Return to prior owner. | Summary included the task, original window deadline and letter. Covering liaison saw the case and owned the task. Handback linked to the previous owner. Both due dates survived. | Existing | Pass |
| D07 | Supervisor posts a Council Member request with a deadline. Recipient reads and acknowledges assignment. Add immediate competing work. | Original author, target, exact deadline and active flag retained. Read and receipt were separate from completion. Immediate hard deadline ranked ahead of routine referral work. | Existing | Pass |
| D08 | Attempt closure with active work, then with a pending agency request. Explicitly retain the request and reopen. | Task blocked closure. Unconfirmed agency retention returned 400. Confirmation preserved the window and recorded the dependency IDs in closure history. Reopening left original due date intact. | Existing | Pass |
| D09 | Link to wrong accessible case and correct before any further work. Reject stale or unsafe moves. | One original message, same window and due date. Two association events, new activity case, old agency clock removed and correct new clock. Reviewed and ambiguous moves returned 400. | Audit | Pass within narrow scope |
| D10 | Replay inbound, outbound, approval, conversion, assignment and acknowledgment. Race two sends and two approvals. | One incoming and one outgoing activity in retry test. One receipt with stable acknowledgment. One task per conversion. Concurrent sends both returned 200 with the same ID. Approvals returned 200 and 400 with one task. | — | Pass |
| D11 | Use peer, prior owner and anonymous sessions against records and deep links. | Inaccessible case, other mailbox, handoff, read, acknowledgment, return and cancellation were denied. Lists excluded inaccessible rows. Old notice hid title and reason. Former mailbox showed a restricted placeholder only. | Both | Pass |
| D12 | Exercise 100 cases, search oldest, traverse pages, filter suggestions, compare notifications and run CARE. | Four pages covered 100 distinct cases. All 100 windows attached in Edge. Ten suggestions filtered to one. Staff counts agreed and 60 aged reviews were due for Aster. | Audit | Pass |
| D13 | Exit the first Django process, boot a second against the same isolated database and advance ten calendar days. | Matching manifest of window IDs, owners, threads, due dates, suggestion IDs and decisions, unread post references and unacknowledged ownership rows. AUD-001 was seven days late, carried to Dec 21. | — | Pass |
| D14 | Age a low-priority case 180 days alongside 15 higher priorities. Import and acknowledge mail, discuss and acknowledge assignment and CARE recommendation. | No meaningful review source appeared. The old review was selected under constrained capacity and the existing aging allocation was used. | — | Pass |
| D15 | Creator claims a case then transfers to an eligible peer with open work. | Two ownership rows, one active. Owner task followed the transfer. Separately delegated supervisor task stayed assigned. Deadline and dependency retained, one peer notice. | Both | Pass |

## Findings and remediation

| Severity | Reproduced condition | Change and regression coverage |
|---|---|---|
| Critical | After a handoff the mailbox API masked the linked case but still returned the former owner's subject and message text. | List and detail now return a minimal restricted row, with no content, addressees or references. Read changes and outbound replies require access. React handles empty restricted threads. D11, existing Mail access tests and the mixed mailbox Edge check. |
| High | Ordinary active tasks stayed with a liaison who lost access during temporary and permanent transfers. | Assignment moves active tasks held by the outgoing owner or unassigned case creator. Separately assigned work and finished tasks are excluded. D06 and D15 verify preservation and handback. |
| High | Closure with an open agency inquiry succeeded without warning and removed the case from CARE. | Preflight lists unresolved agency dependencies and tasks. Server checks again, requires explicit retention and records the dependency IDs. Active tasks still block closure. D08 and existing browser suite. |
| High | Replaying assignment to the current owner ended the previous ownership and created another notification. | Reuse the active ownership row on same-owner requests. D10 checks identity and count. A later transfer back is a distinct operation. |
| High | Two simultaneous deliveries of one client ID produced a SQLite lock exception. | SQLite IMMEDIATE reserves the writer before transactional reads. Two independent connections now agree on one send and one approval. D10. This also serializes other atomic transactions and is a trade-off for local SQLite. |
| High | An incorrect tracked link could put the only agency clock on the wrong case with no safe ordinary correction. | D09 adds atomic correction only for a single untouched inquiry with verified prior agency links. The original message, dependency and window IDs survive. No bulk rewriting of evidence. |
| Medium | The Follow-ups list made 512 SQL queries at 100 windows. | Defer batching and pagination to a separate change. Preserve full search, cross-thread reply review and access filtering when optimizing. |
| Medium | A single late retry after a different owner takes over cannot reliably be distinguished from a fresh supervisor assignment. | Current same-owner replays are safe. Consider a persistent request ID and expected ownership version for future cross-transfer retries. |
| Low | The correction form can offer a move that the server will refuse. | Show eligibility and reasons before submission in a later interface pass. |

## Scope and residual decisions

The correction requires mailbox ownership, access to both cases, a current
revision, a reason, an open target and active agency links on both sides
predating outreach. It excludes held threads, multiple messages, reviewed
or ended windows, reused dependencies, additional activities and associated
tasks. Ordinary Phase 5A corrections still use the existing workflow.
**Blocked for complex cases.** Do not delete or recreate evidence. A
separate owner-approved design should first record link provenance, preview
the affected messages, recipients, tasks, reviews, clocks and handoffs,
then use an audited atomic transfer with stale-version checks and rollback
tests. No correction can undo information already seen.

The review did not backfill historic assignments or repair pre-existing
mislinks in the office database. The original mailbox remains private.
A transferred case's logged evidence follows case access. Held inbound
mail in a restricted mailbox needs an office decision about reviewed
routing. Temporary cover needs manual handback. Closing a case takes it
out of CARE. Retained tracked windows remain in Follow-ups and ordinary
dependencies remain on the case. Acknowledgments and internal discussion
are not evidence of service. Government holidays are still excluded from
the calendar model, meaning weekday holidays count as business days.
Roster projections are recalculated, not archived. No AI or external
systems participated.

