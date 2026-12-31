# What counted as neglect in Phase 4G

**A measured gap is an active case with at least one due service obligation still unmet after the day's work.** It is a proxy for possible neglect. It cannot establish staff fault, injury or the quality of a conversation. An old case awaiting an answer with all checks current contributes zero. A newly admitted case with inherited, overdue review history can contribute immediately. We do not count any days before admission.

The owner described low-priority displacement as very common, missed agency follow-ups and premature closure as common, and missed updates, repeat calls and absence-related neglect as intermittent. These firsthand observations set priorities. No frequencies were fitted to them. The simulated rates below are not measurements of an office.

## Requirements and current support

|Approved behavior|Source review at b82d63b|Research handling and remaining application work|
|---|---|---|
|Flag low priority after 14 calendar days|backend/care/models.py sets 3/7/14 days. recommendations.py starts preview at 80% and raises the tier at target.|Count a gap only at target if still unmet. Distinguish preview and due in staff guidance. No new production alarm.|
|Agency follow-up at five business days, repeated while unanswered|care/clocks.py uses elapsed calendar days from dependency creation or last outreach. The office follow-up default is seven calendar days.|Compute five subsequent Monday–Friday days from actual inquiry or last outreach. A response stops the obligation before allocation. A missed reminder stays overdue instead of starting a new timer. Define holiday and office calendars before release.|
|Case-specific communication|CARE and Simulation 3.0 use a common constituent_days setting.|Research cases carry independent intervals. Seven or fourteen days with equal probability tests variation only. Later provide staff-selected intervals, change history and access checks.|
|Agency confirmation generally suffices, contradictory constituent evidence calls for investigation|cases/models.py records outcomes and evidence notes. cases/services.py requires outstanding tasks addressed. There is no automatic evidence adjudication.|Uncontested simulated replies satisfy the agency dependency without a second constituent sign-off. Independent readiness and required work still apply. A controlled contradiction fixture blocks resolution and closure pending investigation. No guessed conflict frequency. A real keep-open recommendation, evidence capture and staff decision remain future work.|
|Documented review can conclude nothing can yet be done|CaseReview requires assessment and next action. CARE uses reviewed_at independently of tasks.|When blocked, the synthetic assessment identifies the missing report and next check. Only a substantive review or evidenced bundle gets review credit. Staff determine adequacy in practice.|
|Opening, ownership, priority changes and deferrals cannot earn review credit|care/clocks.py anchors on opening or reopening in the absence of a review. Task deferral changes a due date. Review records are separate.|Opening is a baseline, never a review. Reopening starts a fresh episode without adding review credit. Delegation never changes ownership. Priority edits, reassignment and snoozes do not generate review evidence. Dynamic reprioritization was not simulated.|
|Protect attention without displacing imminent hard work|CARE 1.1 reserves a fraction of the remainder after risky hard work and promises.|Tested a total-minute review floor behind live at-risk hard work and a longest-wait ordering. Neither is deployed. Recommendations remain subject to staff judgment.|

## Daily measurement · neglect-1

The unit is a case on an active calendar day. Measure after executed service. A review due at day 14 performed that day avoids a gap. Each priority uses its own interval. A review recorded earlier can prevent later debt. The review clock uses the latest substantive assessment or episode baseline. Updates use only substantive communication. A failed or superficial attempt leaves the obligation open. Inquiry and follow-up clock starts are separate from constituent contact.

- **R** means review due without documented service. **A** means unanswered agency follow-up due without outreach. **U** means update due without confirmed communication. **C** is the subset of U with no attempt that day. An unanswered agency inquiry does not earn A until its target. Follow-up reminders do not stack.
- **Affected** is the percentage of all distinct admitted cases with any R, A or U. Low incidence restricts both numerator and denominator to low-priority cases. Never-eligible and newly admitted cases remain in these population denominators. The agency conditional denominator is cases actually initiating an inquiry.
- **Gap days** count the union once per case-day. Component counts overlap. The stricter measure uses R, A or C. Staffed gaps are days with positive owner capacity. Both are sensitivity measures. Weekend exposure is retained because constituents still wait. The business-day agency count removes Saturday and Sunday exposure.
- **Spells** are consecutive gap days, even if the category changes. Closure interrupts a spell. Repeated means two or more spells for the same case in the window. Duration is gap days divided by spell count within a run. Left and right boundaries truncate spells. An uninterrupted long lapse may become two shorter ones after intervention, so lower duration need not mean fewer repeats.
- **Longest review gap** includes inherited age, the time up to each review and the terminal active interval. It is distinct from days beyond the target. Episode resolution divides resolved episodes by all opened episodes. The manual backlog counts unfinished overdue tasks, not future jobs or derived service reminders.
- Hard-date misses divide completed-late plus unfinished overdue hard jobs by hard jobs due within the observation window. Commitments and service gaps are separate. Hard dates are a safety proxy. The simulation has no independent emergency or harm classification. Never infer emergency status from elapsed age.

A five-business-day interval after weekday outreach usually lands on the same weekday as seven calendar days. Without holidays or weekend shifts, the study does not identify a benefit from changing calendar arithmetic alone.

## What the data can support

The combined experimental rule reduced low-priority affected incidence from 42.58% to 33.90% across equally weighted workloads. A separate descriptive check of [priority traces](priority.csv) found 725 of 4,234 low-priority cases with overdue reviews versus 1,095 under CARE 1.1. The same count among high-priority cases rose from 5,278 to 5,348 of 7,797. The medium-priority count fell from 3,478 to 3,371 of 8,549. These are pooled counts, not the preregistered scenario-weighted rates. The change shifted some attention between groups.

In ordinary workloads 1,119 of 2,295 baseline gap days fell on weekends. Restricting to owner-staffed days reduced baseline exposure to 38.85 days per run versus 22.60 under the combined rule. The difference therefore persisted outside weekends. The separate absence scenario was less conclusive about total duration. See the [technical report](technical-report.md).

Neither repeat inbound calls nor premature closures have measured rates here. The model can test a conflicting-evidence branch, but it cannot establish real resolution quality, detect undisclosed contradictions or estimate how many calls an update would prevent. No staff workflow changed. For now [retain CARE 1.1](owner-report.md).

