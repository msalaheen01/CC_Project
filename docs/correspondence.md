# Phase 5A · Simulated Outlook

## What changes for a liaison

Open **Mail** and read the agency conversation. Check the suggested name, address or reference against the message. Choose the correct case and press **Confirm link**. Leave it unmatched if unsure. You can find it later with the Unmatched filter.

The latest message appears in case activity. From then on, you can reply in the same thread without copying each exchange into the case by hand. **View conversation** opens the original mail from the timeline. The case title in Mail takes you back. You still decide what the reply means, review the case and update the constituent separately. Even “work complete” does nothing to the case status.

## Try the fictional example

Use the README setup and local servers. For the optional sample account on a local demo database run these commands from the repository root.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
.\backend\.venv\Scripts\python.exe backend\manage.py seed_workflows
.\backend\.venv\Scripts\python.exe backend\manage.py seed_correspondence
.\backend\.venv\Scripts\python.exe backend\manage.py changepassword flow_linden
```

The last command sets a local password interactively. Skip it if the fictional account already has one. Neither seed command sets credentials. Both skip an already seeded batch.

1. Sign in as flow_linden. Open **Mail → Inbox → Loose railing**. The Sent folder also includes this thread. Use **Mark read** or **Mark unread** to change the incoming messages together. Opening mail leaves flags alone.
2. Verify Oak Sample and FLOW-1. Confirm the link. Check that the inspection reply alone appeared in activity. Survey map can stay unmatched.
3. **Reply** with “Please confirm the visit date.” Then **Simulate response** with “Friday, Ref: SC-401”. Both should appear in activity. Use only fictional data in free text. No mail leaves the app.
4. Simulate “Ref: SC-902”. Inspect the hold. Select the original case, explain the discrepancy and choose whether to log all held messages or leave them in the mailbox. Resume. If uncertain, keep the hold.
5. **Correct link** requires a reason and moves all logged entries to a different accessible case. Check **Link history** and both timelines. This cannot undo previous disclosures.
6. **New message** or **Simulate incoming** starts a separate unlinked thread. Choose a fictional agency and use a recipient or sender such as desk@cove.example.test. Enter any CC addresses separated by commas.

## Implementation

React Mail.tsx uses the existing session and CSRF client. Django correspondence owns its own migration, models and transactional delivery and association services. No new dependencies, network mail transport, AI or scheduled work. Production CARE 1.1 and research stay separate.

| Relative API | Behavior |
|---|---|
| GET /api/mail/ | Staff address and own conversations. Search and filters run in React. |
| POST /api/mail/ | Compose with agency ID, correspondent, subject and draft fields. |
| GET /api/mail/{id}/ | Messages, visible case choices, evidence, accessible link changes and revision. |
| POST /api/mail/{id}/reply/ | Draft fields only. The thread fixes subject, agency and endpoints. |
| POST /api/mail/{id}/read/ | Set unread boolean on incoming messages. |
| POST /api/mail/{id}/link/ | Send case ID and current revision. Corrections and reviews require reason. During a hold, exclude=true leaves pending mail out of activity. False imports it. |

Draft fields are client_id (stable UUID per submission), inbound (boolean), body and optional cc (array). External address fields must end in .test. The server derives the individual work address from StaffProfile. Successful writes return the thread id. Stale confirmation returns 400. Missing profiles and other mailboxes return 404. Roles alone never open a coworker's mailbox.

### Matching and holds

Matching orders visible cases by labeled reference overlap (10 each), full or preferred name with surname and street or issue location (4 each), case title (3), previously confirmed agency correspondent (2) and active agency link (1), then case ID. These are ordering weights only. No choice is preselected. Find case filters the entire accessible list including zero-evidence options. Internal numbers stay in the local case picker and links.

Names and locations ignore punctuation and case. References require a label and at least one digit, for example Ref: SC-401, ticket 45 or 311 complaint #10023. Case titles, descriptions, manually entered activities and confirmed same-agency mail in this mailbox supply reference context. A changed known number of the same kind, multiple new numbers of one kind, an unfamiliar number linked to another visible case, or a distinct name or location matching another visible case can suspend logging. Additional messages wait too. The rules cannot recognize every identifier or distinguish every shared address. Check the context yourself.

### Records and boundaries

- Thread holds mailbox, agency, correspondent, subject, current case, pause and revision. Message retains original body, plain-text excerpt, sender, recipient, CC, time, direction, references and read state. Direction plus sent_at distinguishes outgoing inquiries from incoming responses. Subject references are derived separately. The thread preserves earlier messages without timeline backfill.
- Confirmation copies the newest message, including an outgoing message if that is latest. Each subsequent accepted message maps to one CaseActivity. The client UUID protects retries and the unique activity relation supports corrections in place. The timeline sorts by occurrence time and ID, newest first. Common quote markers such as >, Original Message, From headers and On … wrote are stripped only from activity. Unusual formatting can over- or under-trim.
- The responsible staff snapshot is the active case owner at logging or reassociation, null when unassigned. Mailbox ownership is independent. The audit stores actor, old and new case, reason, time and affected or excluded message IDs. No mail editing or deletion endpoint exists.
- Existing visible_cases rules govern choices and association. After loss of case access the mailbox shows a restricted placeholder and new inbound messages are held. Both cases must be accessible for correction. [Phase 5D](phase-5d/README.md) limits tracked corrections to isolated inquiries. Other authorized case readers see imported text without access to the original mailbox.
- Imported activities have no coded evidence, dependency or contact result. They create no review, closure, task or inference that an inquiry has been answered.

## Limits and open decisions

This is a small local prototype. It loads the mailbox and scans accessible cases, uses plain text, one agency contact per thread and optional CC, and has no attachments, background sync or persisted drafts. SQLite transactions and unique constraints protect stored data, but competing writes can require retry. No high-concurrency guarantees were tested.

Decide how mailbox coverage should work after transfers, whether mixed threads need per-message separation, how to handle incorrect links without a known replacement, which additional reference formats matter, and how long to retain originals and corrections. Staff must still assess whether an agency response is substantive. No follow-up automation is included.

See [verification and screenshots](phase-5a-verification.md).
