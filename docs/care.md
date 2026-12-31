# CARE · Case Attention and Review Engine 1.0

CARE recommends next actions for fictional casework. Staff decide what to
do. Opening a dashboard, inspecting a recommendation or acknowledging it
does not create a task, count as communication, record a review, close a
case or change assignments. No AI service, background worker or external
system is involved.

## Research foundations

This prototype adapts priority aging, deadline ordering and information
freshness to human workflows.

- [Liu and Layland, Scheduling Algorithms for Multiprogramming in a Hard-Real-Time Environment (1973)](https://doi.org/10.1145/321738.321743)
  motivates considering absolute deadlines and limited processing time.
  Human work has variable durations, interruptions and discretionary judgments.
  Processor scheduling guarantees do not transfer to these queues.
- [Yates et al., Age of Information: An Introduction and Survey (2021)](https://doi.org/10.1109/JSAC.2021.3065072)
  motivates measuring the age of useful information at its recipient.
  The [open manuscript](https://arxiv.org/abs/2007.08564) discusses freshness
  under resource constraints. CARE uses recorded communication events and
  labels unverified outbound delivery as a proxy. It does not measure network
  generation delays or infer that a resident read a message.

The four tiers, reserve, estimates and thresholds are local design choices.
These are experimental defaults, not official policy. Comparative effectiveness
has not been evaluated. There is no claim of optimality or universal protection
against starvation.

## Policy and sources

Administrators use Dashboard → Scheduling policy to publish an immutable
snapshot through the API. The highest published ID is current. Unchanged
settings carry forward. Days and minutes accept integers from 1 through 3650,
and the reserve accepts 0 through 100 percent.

| Setting | Initial value |
| --- | --- |
| high_days, medium_days, low_days | 3, 7, 14 calendar days |
| constituent_days | 7 days |
| response_days | 7 days, an independently adjustable initial assumption |
| followup_days | 7 days |
| aging_percent | 20% after deadline protection |
| review_minutes, update_minutes, followup_minutes | 10, 5, 10 minutes |

Intervals use continuous UTC elapsed time, including weekends and absences.
One day is 86,400 seconds. The daily capacity boundary is the next midnight
in the assignee's IANA zone. Browser timestamps use the viewer's local zone.
A daylight-saving change can therefore move a displayed due hour.

For evaluation instant t, source s and target D days, normalized age is
`max(0, t − s) / (86,400 × D)` with the numerator in seconds. The target
instant is s plus D days. Ratios are unbounded. A low-priority case reviewed
7, 14 or 21 days ago has a ratio of 0.50, 1.00 or 1.50 respectively.

| Clock | Recorded source | If absent |
| --- | --- | --- |
| Meaningful review | Latest explicit review during the current lifecycle | Latest reopening, otherwise original opening |
| Constituent | Latest confirmed or proxy substantive outbound update | Original opening, shown as a baseline |
| Agency response | Latest substantive inbound response for that dependency | Dependency creation, marked unanswered |
| Agency outreach | Latest recorded staff contact for that dependency | Dependency creation |

Only review age restarts on reopening. Earlier history is retained. Viewing a
record, receiving an unrelated letter, completing a review task or recording
a failed call does not create a review. Unclassified legacy communications
provide no evidence for these clocks. No response is distinct from a stale
response. Stale agency information alone does not trigger another contact.
Waiting for another party carries no automatic judgment about staff effort.

## Generation, eligibility and ranking

The [engine](../backend/care/engine.py) loads the authorized case scope and
uses one evaluation timestamp. The owner receives derived work. An unassigned
case falls back to the creator's staff profile, matching unassigned case
access. Supervisors can see coverage gaps for missing or inactive staff.
Manual tasks remain with their actual assignee. CARE never grants case access.

```text
for each active case:
    compute independent clocks from recorded evidence
    match active review and constituent tasks by case and action
    match agency tasks by dependency, or a single unambiguous agency
    generate only missing recommendations
    include due updates and due agency outreach at ratio >= 1
    begin reserving review opportunities at ratio >= 0.80
for each staff profile:
    estimate deadline feasibility for active tasks
    withhold future tasks except deadline or urgent blocked warnings
    rank eligible items and visible exceptions
    allocate whole jobs within remaining daily capacity
    report excess work, blocked items and coverage requests separately
```

Closed cases and terminal tasks drop out. Matching pending or in-progress
tasks replace derived suggestions. Distinct manual task IDs are independent
obligations even if their titles match. Do not create duplicate tasks for
one promise. Missing active contact details produce an obtain-information
action. An inaccessible assignment generates a blocked coverage warning for
authorized managers.

1. **Deadline protection.** Hard deadlines with zero or negative estimated
   slack, including overdue deadlines. Earliest external deadline first, then
   least slack. A dated follow-up alone never creates an external deadline.
2. **Mandatory service.** Due, overdue or at-risk staff commitments and
   reviews at or above 1.00. Earliest due first, then highest normalized ratio.
3. **Freshness and aging.** Due communications, normal dated work at or
   beyond its follow-up time and approaching reviews. Highest ratio first,
   then earliest due. For a dated task use
   `max(0, 1 + (t − due) / followup_interval)`. A protected external deadline
   uses its own due date for the displayed ratio.
4. **Other actionable tasks.** Earliest due first. Future-release external
   obligations can appear as blocked warnings and consume no minutes.

Secondary ordering uses high before medium before low, active CM monitoring,
CM referral, larger deferral count, earlier creation, case ID, task ID and
stable item key. CM flags cannot change a tier. A manual task may be available
before its due date. A deferral changes follow-up urgency and history, never
the hard deadline, earliest actionable date or underlying review evidence.

## Capacity and examples

For each intersecting shift, multiply its explicit available minutes by the
fraction of elapsed shift duration inside the time window. Sum and round down
to whole minutes. There is no second casework discount. A 4-hour shift with
180 available minutes and 2 hours left contributes 90 minutes. Zero-minute
absences and empty days contribute nothing.

For each task, check the window from the later of now and its release to the
deadline. Slack is capacity minus required minutes. Check both that window
and cumulative demand from now. Include other hard deadlines no later than
this deadline. For non-hard checks also include commitments due by then,
counting a task only once. Use the smaller slack. For example, two 20-minute
external obligations competing for 30 minutes by the same deadline each
show a 10-minute shortfall. Surface coverage even when staff can attempt
some work today.

Allocate protected external tasks and mandatory commitments first. Reserve
the configured percentage of remaining minutes, rounded down, for reviews.
A whole review may cross the reserve boundary if it still fits the day.
Release unused reserve, then fill remaining time in ranked order. Jobs too
large to fit go to overflow, allowing smaller jobs to fit. Unselected urgent
items request coverage. A 10-minute job and 5 minutes left yield 10 minutes
of overflow and 5 minutes unused. Overflow measures unselected work rather
than a net deficit.

A 21-day neglected low-priority case outranks a new high-priority ordinary
task. When all available time goes to external deadlines the review remains
visible for escalation. An agency dependency open 16 days with no reply and
a staff contact yesterday has response ratio 16/7 and outreach ratio 1/7.
There is no new automatic outreach. A due constituent update remains eligible.

These estimates assume capacity is spread uniformly and do not book time,
model interruptions or guarantee task completion. A refresh uses the current
database, not a historical reconstruction. It does not deduct unrecorded work.
The prototype reads authorized records on demand and compares competing
deadlines pairwise. Larger workloads need profiling and concurrent-user tests.

## Use and diagnostics

Open Dashboard for the daily queue and Refresh queue to recalculate. Open
the linked case to record a review, communication or task disposition. Use
Defer follow-up on a persistent task to enter a later date and a reason.
Derived items have no stored due date to defer. Acknowledge marks a
recommendation as seen for the signed-in user and leaves it in the queue.
The key includes the case, action, task, dependency, applicable due time and
policy version. A new key needs a new acknowledgement.

Show scheduling insights defaults on and persists per Django account.
Disabling it changes presentation only. Critical capacity warnings remain.
Setting CARE_INSIGHTS=0 in the Django environment hides the technical UI
globally and omits detailed clock and ranking fields from ordinary responses.
Administrator API diagnostics retain them. See the [API guide](api.md).

## Verification

Run the [README checks](../README.md) with fictional data only. The fixed-time
CARE tests cover independent dependencies, failed contact, unverified delivery,
explicit reviews, reopening, deduplication, protected deadlines, overlapping
demand, partial shifts, absence, overflow, reserve release, permissions,
acknowledgement, versioning and display independence. Stress fixtures add
successive CM-monitored high-priority arrivals, repeated deferrals and an
impossible deadline backlog. One test defers a review 12 times during 12
new arrivals. At a review ratio of 10 it receives the only 10 available
minutes. Adding a 10-minute expiring external obligation moves the review
to overflow with a coverage warning. These are functional scenarios, not benchmarks.

During Phase 4B the backend suite passed 44 tests, and frontend lint and
production build passed. The isolated Edge suite verified queue overflow,
acknowledgement, display persistence across reload, team workload, policy
publication and case insights alongside the earlier workflows. Global hiding
was verified at API level. Other browsers, real-world productivity, load and
long-term fairness have not been evaluated.
