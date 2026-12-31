# Phase 4F-A · Production correctness and integrity

Production recommendations now identify CARE **1.1**. The scheduling-policy database ID remains the version of configurable office settings. The code revision does not edit those settings. This release addresses B01, B02 and B05 from [Phase 4E](phase-4e-findings.md). The remaining simulation questions are outside this release.

## Version boundary

- Production uses backend/care/engine.py, capacity.py, clocks.py and recommendations.py. Its tier ordering and residual aging reserve remain the v1 design. It never imports the experimental allocator.
- The Evaluation Lab uses backend/evaluation/legacy_v1 for capacity, clocks and recommendations, copied from e0a986d. Its adapter pins the original default values independently of future office settings. Both the CARE 1.0 comparator and the experimental policies use the historical candidate pool. Variants import historical ranking. The historical risk defect is retained there deliberately.
- Reproduce the original study with the archived inputs and pinned comparator. Do not interpret the resulting metrics as evaluation of 1.1. No workload, parameter, v2 policy or archive was revised. No v3 implementation or automatic task execution was added.
- The [original characterization module](phase-4e-characterization.py.txt) is retained verbatim outside test discovery. The executable Phase 4E probes now assert the approved outcomes and compare old and new slack on the same fixture.

## B01 · Deadline demand windows

The unit of analysis is one worker at an explicit evaluation time. There is no borrowing of other workers' minutes. Each job's effective release is the later of now and actionable time. Shift capacity is prorated over elapsed overlap with a half-open window. Gaps and zero-capacity absences provide zero minutes. Sum fractional contributions before rounding down to whole minutes. Daily capacity ends at the next local midnight. Deadline checks use recorded shifts through the relevant endpoints.

For each hard date and explicit commitment compute available minutes from release to due minus the job estimate. This is individual slack. For collective demand charge the job once at its earliest still-live binding date. A single job with both dates cannot contribute its duration twice. An expired date stays overdue with zero remaining supply. If no live binding date remains, its debt is excluded from the test of still-achievable dates. The late task remains in the queue and may still consume capacity under v1 ranking. A date exactly at evaluation time has zero remaining minutes.

For each distinct release L, accumulate minutes of jobs released at or after L and due by each endpoint R. Window margin is available minutes in [L,R) minus that demand. A reverse sweep keeps the minimum margin for all right endpoints at or beyond each job's date. Taking the minimum across eligible left endpoints covers every enclosing release/deadline window. Moving a boundary inward until a release or deadline cannot add supply, so those endpoints suffice for this demand check. Ordinary follow-ups are tested as insertions at their own target against binding demand. They do not crowd one another out as mandatory deadlines.

The API exposes individual_slack and individually_feasible for the single-job minute test, slack and workload_deficit for the limiting workload test, and window_start and window_end for the witness interval. Expired checks have no remaining window. A negative margin establishes insufficient estimated minutes. Zero is an exact fit with risk flagged for lack of buffer. Positive slack gives no guarantee of completion. An alert identifies a shared bottleneck, not the particular job that must miss. The interface shows both slack values when insights are visible.

In the audit example the jobs need 35 and 30 minutes. Each has five minutes of individual headroom. The interval from minute 60 through minute 110 supplies 50 minutes for 65 minutes of work. Both receive workload slack −15 and a risk flag.

**Cost.** For n open tasks and s recorded shifts per worker, sorting and validating shifts costs O(s log s). At most n release and 2n date endpoints require O(ns) supply calculations. Each release takes O(n) to accumulate demand, compute suffix minima and update task checks. Total time is O(s log s + ns + n²), with O(s + n) extra space. This excludes ORM loading, service generation and queue ordering. The engine reads shift history to detect conflicts spanning the evaluation boundary. Large histories may warrant targeted overlap queries later.

**Limits.** Uniform prorating assumes casework minutes spread across each shift. Undeclared availability contributes nothing. Indivisible actions, fragmentation, future arrivals, competing nonbinding work and incomplete calendars can all defeat an apparently feasible plan. The allocator still produces a ranked daily queue rather than an exact start-time schedule.

## B02 · Service recommendations

Matching now follows task generation for the current worker. A future task cannot stand in for service needed now. A future hard deadline or flagged promise can still appear separately as blocked. An actionable task with the correct service type can represent the obligation now even if its manual follow-up date was deferred. Deferral changes due time, not release time. If a short service fits today's capacity but a longer manual task does not, the short action remains available.

- Match agency follow-ups by dependency. An unlinked agency task matches only when a single open agency dependency makes it unambiguous.
- Keep review aging and elevate due updates and outreach to their service urgency when represented by ordinary tasks. Retain stronger deadline and promise tiers. The original manual date remains in task risk details.
- Deduplicate derived service against an eligible task for that assignee. Preserve separate explicit tasks, access checks and release restrictions. A task elsewhere cannot hide the owner's need for service. The test checks gross shift capacity, without predicting competition later in the queue.
- Task completion records task disposition only. A substantive review or qualifying activity is still required to advance its corresponding clock. An outstanding service can resurface after completion. The model does not infer verified contact from task titles.

## B05 · Shift integrity and rollout

Run these from the repository root on an existing installation. A fresh installation runs migrate first.

```powershell
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
.\backend\.venv\Scripts\python.exe backend\manage.py migrate
.\backend\.venv\Scripts\python.exe backend\manage.py check_shifts
```

The read-only command exits with an error and lists affected shift IDs if it finds conflicts or invalid capacity. Review the intended schedule with an authorized manager and correct the records in Staff. Separate adjacent shifts may touch. For an absence, split the schedule or reduce availability instead of layering a second overlapping shift. A zero-minute row still occupies its interval. Recheck until clean. No migration deletes, merges or silently rewrites existing shifts.

1. WorkShift validation checks duration, overlap and capacity. The atomic service locks the staff row on databases that support row locking and translates recognized guard failures to validation errors. SQLite does not provide row locking through select_for_update.
2. Migration cases.0005_shift_guards adds reversible SQLite BEFORE INSERT and UPDATE triggers. They reject same-worker intersections and invalid capacities, including direct ORM writes. Updates exclude the old row itself. SQLite serializes writes and can also report contention. These guards assume Django's UTC timestamp representation. Julian-day duration comparisons allow a millisecond of rounding tolerance. They are SQLite-specific and do not add a portable exclusion constraint. Validate trigger installation after future SQLite table rebuilds.
3. On read, cases/shifts.py sorts each worker's records and tracks the furthest end. If the next start is earlier, both records are marked invalid. This also finds nested and chained conflicts. Nonpositive spans and capacity outside the physical duration are excluded. Entire affected shifts contribute zero, even if only partially overlapping. This can understate capacity pending repair. The daily and team views flag excluded current or future shifts via excluded_shifts. The command also covers past records.

See [verification](phase-4f-a-verification.md) for tested boundaries and limitations.

