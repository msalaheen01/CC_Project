"""No database writes or implicit wall-clock reads."""
from datetime import timedelta


def clock(source, baseline, days, now, evidence):
    anchor = source or baseline
    elapsed = max(0, (now - anchor).total_seconds()) / 86400
    return dict(source=source, baseline=baseline, evidence=evidence if source else "none",
                days=elapsed, target_days=days, ratio=elapsed / days,
                due=anchor + timedelta(days=days))


def calculate(case, policy, now):
    reopened = [e.changed_at for e in case.status_events.all()
                if e.from_status == "closed" and e.to_status == "open" and e.changed_at <= now]
    start = max([case.opened_at, *reopened])
    review = max((r.reviewed_at for r in case.reviews.all()
                  if start <= r.reviewed_at <= now), default=None)
    activities = sorted((a for a in case.activities.all()
                         if a.occurred_at <= now and a.contact_result != "not_reached"
                         and a.activity_type not in ("internal_note", "attempted_contact")),
                        key=lambda a: (a.occurred_at, a.pk), reverse=True)
    update = next((a for a in activities if a.direction == "outbound"
                   and a.evidence in ("confirmed", "proxy")), None)
    agencies = []
    for dep in sorted(case.dependencies.all(), key=lambda d: d.pk):
        if dep.party != "agency" or dep.resolved_at or dep.created_at > now:
            continue
        related = [a for a in activities if a.dependency_id == dep.pk
                   and a.occurred_at >= dep.created_at]
        response = next((a.occurred_at for a in related if a.evidence == "response"
                         and a.direction == "inbound"), None)
        contact = next((a.occurred_at for a in related if a.evidence == "outreach"
                        and a.direction == "outbound"), None)
        agencies.append(dict(
            dependency=dep.pk, agency=dep.agency_id, description=dep.description,
            response=clock(response, dep.created_at, policy.response_days, now, "response"),
            followup=clock(contact, dep.created_at, policy.followup_days, now, "outreach"),
        ))
    return dict(
        review=clock(review, start, getattr(policy, case.priority+"_days"), now, "review"),
        constituent=clock(update.occurred_at if update else None, case.opened_at,
                          policy.constituent_days, now, update.evidence if update else "none"),
        agencies=agencies,
    )

