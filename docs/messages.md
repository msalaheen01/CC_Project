# Phase 5C • Internal collaboration

## Try it locally

Use the README setup, migrations and local servers. Use fictional staff
profiles only. The optional seed_messages command needs seed_workflows.
It adds one fictional high-priority case, TEAM-1, with a cover assignment,
a Council Member referral, channel messages and a direct exchange. It skips
the batch if TEAM-1 already exists. It does not change any passwords.
Use a staff-linked supervisor account to inspect TEAM-1 or two fictional
liaison accounts for the following exercise.

1. Open **Messages**. Choose **General**, select a colleague under
   **Mention staff**, and send a fictional rota question. In the colleague's
   account, look in Notifications, reply in the thread and mark the original
   read. Search for a phrase from the reply. Select a colleague's name
   to start a private conversation.
2. Open an accessible case and select **Discuss case**. Check the case
   selected in the composer. Post a fictional request. For a previously
   unlinked conversation, its author or an authorized supervisor can use
   **Link case** on the original. Confirm the link for the whole thread.
   Linking restricts future visibility. It cannot retract information
   already seen. Keep unlinked channel discussions free of case details.
3. Choose **Create action** on the linked message. Select a task or case
   update, staff member, requested action and due time, then confirm.
   Find the result in **Tasks** and the source under **Internal discussion**
   on the case. Task completion and cancellation use the existing task
   controls. **Open requests** shows unresolved actions even after reading.
4. Try **Council Member referral** with an explicit deadline. The message,
   sender, recording staff, responsible person, timestamp, action and flag
   status stay together. Remove the flag through the existing case flags
   workflow. A referral does not automatically override CARE priority.
5. Try **Temporary coverage** on an owned case with an open agency inquiry.
   Choose a peer, write the summary, review the obligations, correspondence
   and pending deadlines, and set the return time. Enter an explicit
   statement if a section has nothing pending. Confirm the change. The
   original liaison loses case access. Sign in as the covering liaison,
   review the assignment and acknowledge it. Check that the original
   Follow-ups deadline remains. Use **Confirm return to previous owner**
   to restore ownership. A permanent handoff uses the same summary without
   scheduling a return.
6. To simulate an absence, give the recipient a zero-capacity shift and
   a later part-time shift under Staff. Assign a case outside working
   hours. The recipient's dashboard identifies pending off-hours receipts.
   **Review assignments** opens the details. At the next available shift
   these notices are highlighted. Supervisors can review high-priority
   coverage and unacknowledged assignments under Messages.

## Records and permissions

Channels are office-wide. Supervisors and administrators can add or rename
them. Direct messages are visible only to participants. A case link adds
the existing case-access requirement to both channels and direct messages.
Mentions do not grant access. Search filters the authorized messages already
loaded. Replies inherit the conversation destination and case. The logged
discussion is separate from the activity timeline and CARE clocks.

Reading a post and acknowledging ownership are independent. The post stores
its author, timestamp, mentions and readers. Each assignment uses its
CaseOwnership record as the persistent notice, including who assigned it,
when, the initial availability snapshot and the recipient's first acknowledgment.
The current shift display follows roster edits and excludes invalid shifts
and zero capacity. Old records predating the migration have no historical
shift snapshot and no inferred acknowledgment. Previous recipients can
acknowledge old notices without seeing inaccessible case details.

Conversion links an original post and its author to the confirming staff
member, initial assignee, requested action, due time and actual task, flag
or ownership record. A message can create each action type once and can
transfer ownership once. The server enforces confirmation, role and case
checks before writing. Liaisons assign within their role, create tasks
for themselves and use existing case permissions. Direct-message actions
must target a participant. Confirmed operational summaries become visible
to authorized case staff. The private conversation remains restricted.

Internal update requests use ordinary tasks of type Other with a provisional
15-minute estimate. They are not constituent contact. Council Member requests
reuse the existing referral and monitoring flags. A stated flag deadline
is informational. For scheduled work create a task. No scoring, message
interpretation, external communication or change to CARE 1.1 is involved.

## Limits and decisions for the owner

- Temporary coverage uses one active owner. It starts on confirmation.
  The return time is a reminder, not an automatic permission change.
  Supervisors handle inactive previous owners and cross-role returns.
  A later manual transfer supersedes the handback. No parallel access
  or automatic escalation is granted.
- Handoff details are editable snapshots. Review live tasks and Follow-ups
  for later changes. The existing owner-bound document tasks follow the
  transfer. Other independently assigned tasks keep their assignees.
  Supervisors may need to reassign them. Existing deadlines stay intact.
- The navigation badge counts unread posts and unacknowledged assignments.
  It checks periodically and on navigation. Refresh Messages to retrieve
  new content. There are no push notifications or external delivery.
  Channel membership rules, retention, larger-volume pagination and the
  escalation interval for missed acknowledgment are pending decisions.
- A staff profile is needed to participate. Managers without a profile can
  review assignment coverage and configure channels.
- **Phase 5B pending refinement.** A tracked email conversation cannot
  currently be moved to another case. Correcting that association requires
  a decision on preserving evidence, task history and active obligations.
  Phase 5C leaves that restriction in place.


## Verification

Applied cases migration 0006 and api migration 0002. The README checks
passed with 125 backend tests, Django system checks, no pending migrations
or model drift, frontend lint and production build. The seven messaging
tests exercise channel management, mentions, direct-message isolation,
thread access, duplicate conversion prevention, task and update creation,
referral evidence, off-shift notification, acknowledgment, permanent and
temporary handoffs, return, follow-up dates, CARE clock independence and
repeatable fictional seeding.

The separate headless Edge suite passed with fictional users and a temporary
database. It covered a case discussion, mention, threaded reply, search,
referral, a direct message with a cleared case selector, a prefilled handoff,
recipient acknowledgment and return, plus the existing self-assignment,
simulated mail, agency follow-up, CARE and Evaluation Lab workflows.
A backend test evaluates shift transitions including a zero-capacity absence.
Direct and proxied health checks returned ok. The homepage returned HTTP 200.
CARE, Evaluation Lab and historical research directories were unchanged.

