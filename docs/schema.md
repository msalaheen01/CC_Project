# Phase 1 case database

The diagram includes the Phase 2 nullable constituent creator from
`cases.0002_constituent_created_by` and Django's existing User.
All models have generated integer keys. Foreign keys use PROTECT. Django Admin
disables deletion for these tables and makes ownership and status history
read-only. Activity entries can be added and inspected. This protects against
accidental edits in Admin. Direct ORM writes can still alter history or bypass
model validation, so use the services for lifecycle changes and call
`full_clean()` before saving other models outside forms.

```mermaid
erDiagram
    User ||--o| StaffProfile : user
    User |o--o{ Constituent : created_by
    Constituent ||--o{ ConstituentContact : constituent
    Constituent ||--o{ ConstituentAddress : constituent
    Constituent ||--o{ Case : primary_constituent
    CaseCategory |o--o{ CaseCategory : parent
    CaseCategory ||--o{ Case : category
    User ||--o{ Case : created_by
    Case ||--o{ CaseAgency : case
    Agency ||--o{ CaseAgency : agency
    Case ||--o{ CaseOwnership : case
    StaffProfile ||--o{ CaseOwnership : staff
    User ||--o{ CaseOwnership : assigned_by
    Case ||--o{ CaseStatusEvent : case
    User ||--o{ CaseStatusEvent : changed_by
    Case ||--o{ CaseActivity : case
    User |o--o{ CaseActivity : actor_user
```

## Registration and reference data

- StaffProfile stores a job title and an IANA time zone, defaulting to
  America/New_York. Django handles authentication, groups and permissions.
  Timestamps are timezone-aware and the project default remains UTC.
- Constituent stores names, preferred language and creation/update times.
  ConstituentContact permits shared phone numbers and email addresses.
  Primary and active flags are independent. ConstituentAddress preserves
  dated intervals with an optional end. Add a new row when a resident moves.
- CaseCategory and Agency each have unique names and can be deactivated.
  Category validation checks the parent chain for cycles.

## Case history

- Case numbers default to CS- plus 12 hexadecimal characters. A unique
  index rejects collisions. New cases start at medium priority unless specified.
  The initial event has an empty source status. New can become Open or Closed.
  Open can become Closed. Closed can reopen to Open, clearing closed_at
  and preserving opened_at and every earlier CaseStatusEvent.
- All transitions require a nonblank reason. Only closure takes an outcome
  (resolved, partially resolved, referred, unresolved or withdrawn).
  Evidence notes are optional. Status history is authoritative. Transitions
  do not automatically duplicate events in the activity log.
- CaseAgency records lead, supporting or referred-to roles. The many-to-many
  accessor includes history. Use `case.agency_links.filter(ended_at=None)`
  for current links. Partial unique indexes allow one current link per pair
  and at most one current CaseOwnership per case. All owners are primary.
  A case starts unassigned. Transfers use one timestamp for both boundaries.
- CaseActivity separates occurrence from recording time. Use inbound agency
  updates for replies, outbound staff actions for requests, and contact results
  reached or not_reached for successful calls or unsuccessful attempts.
  Leave the result blank when inapplicable. Actor is optional for external events.
  Case and timestamp indexes support activity and status timelines.

## Service example

Run ` .\backend\.venv\Scripts\python.exe backend\manage.py shell` from the
repository root after seeding. This example writes a new fictional case.
The caller supplies the responsible user. The [API](api.md) checks role and
record access before invoking these services.

```python
from cases.models import Case, StaffProfile, Status, Outcome
from cases.services import create_case, assign_owner, change_status

sample = Case.objects.get(case_number="DEMO-001")
owner = StaffProfile.objects.get(user__username="demo_finch")
actor = sample.created_by
case = create_case(Case(
    primary_constituent=sample.primary_constituent, category=sample.category,
    title="Path lamp out", description="Lamp near the fictional ferry stop.",
), created_by=actor)
assign_owner(case, staff=owner, assigned_by=actor, reason="Lighting review")
case = change_status(case, to_status=Status.CLOSED, changed_by=actor,
                     reason="Resident withdrew request", outcome=Outcome.WITHDRAWN)
case = change_status(case, to_status=Status.OPEN, changed_by=actor,
                     reason="Resident requested a second inspection")
```

Each service call is atomic. SQLite serializes writes and does not provide
row-level locking through select_for_update. Concurrent writers can encounter
lock errors. Test contention before expanding beyond standalone use.
