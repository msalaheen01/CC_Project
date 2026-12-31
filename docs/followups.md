# Phase 5B follow-ups

## Daily workflow

1. In Mail, compose a fictional message to a .test address. Leave general
   correspondence selected for a thank-you or acknowledgment. For a request
   choose **New agency inquiry**. Confirm the case after sending. The case
   gains a supporting agency link if missing. Existing roles stay unchanged.
   Reuse the matching dependency
   if offered, or create a distinct request. Earlier unclassified mail stays
   in the mailbox under the Phase 5A rules. Marked inquiries and the latest
   message are logged on confirmation.
2. Open **Follow-ups**. The default view shows outstanding inquiries and
   pending suggestions. Filter by case, agency, original due date or status.
   **No shift** lets a supervisor spot work that needs coverage. Open the
   logged conversation to inspect evidence. Only the mailbox holder can
   navigate into the private mail thread.
3. Use **Simulate response** in Mail, then follow the review link. Choose
   the request the message answers. The app does not infer meaning from text.
   Acknowledgments leave the original clock alone. Uncertain responses stay
   pending. Progress records response evidence. An investigation suggests
   a check-in. Edit its wording and date before approval. That plan appears
   on the reminder and leaves the original due date intact.
4. A document request suggests a normal document task. Approval creates
   one task on the dependency with an editable title and due date, a provisional
   15-minute estimate and the agency excerpt. Manage it under Tasks. A second
   outstanding document task on that dependency blocks approval until reviewed.
   Dismissing either suggestion records the decision and keeps the inquiry.
5. To chase an unanswered request, use **Send follow-up** or select the
   specific follow-up number in a Mail reply. Sending locally records the
   actual outreach, finishes the previous window and starts the next one.
   Simply opening a reminder, editing a plan or changing a task never resets it.
6. If an agency reports resolution, inspect its statement and record an
   assessment before accepting. This resolves only the agency dependency.
   Cancellation requires a reason and is distinct from completion. The
   case, constituent communications, task completion and meaningful review
   remain separate staff decisions. History shows who ended each window,
   when, why and the supporting message when applicable.

## Data and time

The existing Message and CaseActivity hold the correspondence. Outreach
links one logged outbound inquiry to a CaseDependency. Each dependency
can have only one open window. Message client IDs, a one-to-one message
link, transactional writes and a conditional uniqueness constraint guard
replays. A subsequent inquiry on the same request reuses its dependency.
ResponseReview records the actor, classification, evidence, suggestion
decision, edited plan and any resulting CaseTask. An uncertain review can
be revisited. A final classification applies to one request per message.

CARE 1.1 reads the same agency dependency and its outreach and response
activities. There is no extra agency task per reminder. CARE retains its
own elapsed-time thresholds, ranking and allocation, so a CARE item need
not appear on exactly the same calendar date as the reminder. Mail does
not create a meaningful review or constituent update. Closed cases remain
outside CARE but unresolved inquiries remain in Follow-ups.

Agency days are Monday through Friday in America/New_York. Exclude the
send date. Friday outreach is due the next Friday. Saturday and Sunday
outreach also count Monday as day one. Holidays are not yet excluded.
Overdue days count calendar days from the original due date until today
or the recorded end of that window.

Each refresh calculates the next available workday from the current
owner's local time zone and validated shifts. Missing shifts, zero-minute
absences, invalid overlaps and finished shifts do not count. An ongoing
shift counts. The original deadline never moves. The displayed carry date
is a projection from the current roster, not a booked appointment. No
background worker or outbound notification service runs. Past due dates
and completion history persist, but historical roster projections are
not snapshotted when a schedule changes.

The current case owner is responsible, falling back to the creator's
profile on an unassigned case. Assignment history and the original sender
remain intact. Active document tasks created here follow the previous owner
on transfer unless separately delegated. The new owner can continue the
request in a fresh private thread with the same agency. Access to other
staff mailboxes is never granted. Only logged excerpts follow the case.

## Demonstration and limits

Use the README migration and seed commands. A supervisor can inspect
CHECK-1 (overdue ramp investigation for part-time Laurel) and CHECK-2
(permit documents for Linden). Use a linked staff profile to record actions.
The command skips an existing demo batch. Demo schedules are finite.
Add shifts under Staff to demonstrate future coverage if those shifts expire.

Confirm the case carefully. [Phase 5D](phase-5d/README.md) allows moving
one untouched inquiry when both accessible cases already had the agency
link before outreach. Shared and reviewed work remains protected.
Phase 5A correction remains available on ordinary threads. Held
messages require conflict review before tracking. Previously unclassified
mail is not automatically backfilled. For several requests in one reply,
staff must choose the relevant request and review others separately.
The prototype loads the accessible reminder history together, appropriate
for demo volumes. Holiday rules, escalation timing for missing coverage,
policy for cross-case corrections and larger-volume pagination remain open.


## Verification on 2026-12-31

Used the README PowerShell checks with the local virtual environment and
frontend dependencies. Applied correspondence migration 0002. Django check,
migrate --check and makemigrations --check passed. All 118 backend tests
passed, including 10 focused tests in correspondence/test_followups.py.
They cover calendar boundaries, late linking, absence and carry dates,
idempotency, evidence, clock independence, deduplication, suggestions,
multi-agency work, transfers, access control and repeatable demo seeding.

Frontend lint and production build passed. The separate headless Edge suite
passed against a temporary database with fictional users. It exercises
the existing mail conflict flow, a two-hour shift after zero capacity,
a linked inquiry, investigation review, edited approval, repeat outreach,
history, self-assignment and transfer. Repeated overdue carry across multiple
shifts was checked in backend tests. The direct and Vite-proxied health
endpoints returned ok and the homepage returned HTTP 200. Git showed no
changes to docs/baseline, backend/evaluation or backend/care.

