"""Generate obligations, then annotate and order them without persisting tasks."""

VERSION = "1.1"
NAMES = {"case_review": "review", "constituent_update": "update", "agency_follow_up": "followup"}
PRIORITY = {"high": 0, "medium": 1, "low": 2}


def factors(case, task):
    flags = {f.flag_type for f in case.flags.all() if not f.removed_at}
    result = []
    if "cm_monitoring" in flags:
        result.append("CM_MONITORED")
    if "cm_referral" in flags:
        result.append("CM_REFERRAL")
    if task and len(task.deferrals.all()) >= 2:
        result.append("REPEATED_DEFERRAL")
    return result


def explain(case, policy, staff, action, title, code, concept, tier, duration, clock,
            *, task=None, dependency=None, risk=None, blocked="", coverage=False):
    due = clock["due"]
    key = f"{case.pk}:{action}:{task.pk if task else 0}:{dependency or 0}:{due.isoformat()}:{policy.pk}"
    return dict(key=key, case=case.pk, case_number=case.case_number, case_title=case.title,
                staff=staff, action=action, title=title, reason=code, concept=concept,
                algorithm="CARE", version=VERSION, policy=policy.pk, tier=tier, minutes=duration,
                clock=clock, ratio=clock["ratio"], due=due, risk=risk or {}, blocked=blocked,
                coverage=coverage, factors=factors(case, task), priority=case.priority,
                task=task.pk if task else None, dependency=dependency,
                commitment=bool(task and task.commitment), created=task.created_at if task else case.opened_at,
                deferrals=len(task.deferrals.all()) if task else 0)


def task_action(case, task, policy, now, risk, clocks):
    hard = risk.get("hard")
    promise = risk.get("commitment")
    action = NAMES.get(task.task_type, "task")
    protected = hard and hard["risk"]
    mandatory = promise and (promise["due"] <= now or promise["risk"])
    review_due = action == "review" and clocks["review"]["ratio"] >= 1
    if task.actionable_at > now and not (hard or mandatory):
        return None
    due = task.hard_deadline if protected else task.due_at
    days = (now - due).total_seconds()/86400
    ratio = max(0, 1 + days/policy.followup_days)
    clock = dict(source=due, baseline=task.created_at, actionable_at=task.actionable_at,
                 days=days, target_days=policy.followup_days, due=due, ratio=ratio,
                 evidence="deadline" if protected else "commitment" if task.commitment else "follow-up")
    tier, code, concept = 4, "TASK_AVAILABLE", "Available work"
    if protected:
        tier, code, concept = 1, "DEADLINE_PROTECTION", "Deadline Protection"
    elif mandatory:
        tier, concept = 2, "Deadline Protection"
        code = "COMMITMENT_OVERDUE" if days > 0 else "COMMITMENT_AT_RISK"
    elif review_due:
        tier, code, concept, clock = 2, "PRIORITY_AGING", "Priority Aging", clocks["review"]
    elif task.actionable_at > now:
        code, concept = "UPCOMING_DEADLINE", "Deadline Protection"
    elif days >= 0:
        tier, code, concept = 3, "FOLLOWUP_DUE", "Dated follow-up"
    elif action == "review" and clocks["review"]["ratio"] >= .8:
        tier, code, concept, clock = 3, "PRIORITY_AGING", "Priority Aging", clocks["review"]
    blocked = "Not actionable until " + task.actionable_at.isoformat() if task.actionable_at > now else ""
    title = ("Protect deadline: " if protected else "Complete: ") + task.title
    row = explain(case, policy, task.staff_id, action, title, code, concept, tier,
                   task.estimated_minutes, clock, task=task, dependency=task.dependency_id,
                   risk=risk, blocked=blocked, coverage=bool(protected or mandatory))
    if task.commitment and task.due_at < now and code != "COMMITMENT_OVERDUE":
        row["factors"].append("COMMITMENT_OVERDUE")
    return row


def promote_service(row, clock, reason):
    """Preserve stronger deadline tiers while making a due service visible now."""
    if clock["ratio"] >= 1 and row["tier"] >= 3:
        row.update(tier=3, reason=reason, concept="Age of Information", clock=clock,
                   ratio=clock["ratio"], due=clock["due"])


def generate(case, staff_id, owned, tasks, clocks, policy, now, risks, available=None):
    review = clocks["review"]
    update = clocks["constituent"]
    existing = set()
    rows = []
    for task in tasks:
        if task.staff_id != staff_id:
            continue
        row = task_action(case, task, policy, now, risks[task.pk], clocks)
        if not row:
            continue
        rows.append(row)
        action = row["action"]
        if row["blocked"] or action == "task":
            continue
        # A longer job that cannot fit must not hide a shorter service action.
        duration = getattr(policy, action + "_minutes")
        if available is not None and duration <= available < row["minutes"]:
            continue
        dep = task.dependency_id if action == "followup" else None
        existing.add((action, dep))
        if action == "update":
            promote_service(row, update, "CONSTITUENT_INFORMATION_AGE")
        elif action == "followup":
            for agency in clocks["agencies"]:
                if dep == agency["dependency"] or (dep is None and len(clocks["agencies"]) == 1):
                    promote_service(row, agency["followup"], "AGENCY_FOLLOWUP_DUE")
    if owned and review["ratio"] >= .8 and ("review", None) not in existing:
        rows.append(explain(case, policy, staff_id, "review", "Review case", "PRIORITY_AGING",
                            "Priority Aging", 2 if review["ratio"] >= 1 else 3,
                            policy.review_minutes, review))
    if owned and update["ratio"] >= 1 and ("update", None) not in existing:
        rows.append(explain(case, policy, staff_id, "update", "Update constituent",
                            "CONSTITUENT_INFORMATION_AGE", "Age of Information", 3,
                            policy.update_minutes, update))
    for agency in clocks["agencies"]:
        dep = agency["dependency"]
        follow = agency["followup"]
        matched = ("followup", dep) in existing or (
            len(clocks["agencies"]) == 1 and ("followup", None) in existing)
        if owned and follow["ratio"] >= 1 and not matched:
            rows.append(explain(case, policy, staff_id, "followup",
                                "Follow up: "+agency["description"], "AGENCY_FOLLOWUP_DUE",
                                "Age of Information", 3, policy.followup_minutes, follow, dependency=dep))
        for row in rows:
            if row["dependency"] == dep or (row["action"] == "followup" and
                                             not row["dependency"] and len(clocks["agencies"]) == 1):
                row["response"] = agency["response"]
                row["outreach"] = follow
                if agency["response"]["ratio"] >= 1:
                    row["factors"].append("AGENCY_RESPONSE_STALE")
    for row in rows:
        if row["action"] in ("review", "update"):
            row["service_clock"] = review if row["action"] == "review" else update
    return rows


def eligibility(rows, case, accessible):
    contact = any(c.is_active and c.value.strip() for c in case.primary_constituent.contacts.all())
    for row in rows:
        if not accessible:
            row.update(blocked="Assignee lacks access or is inactive. Reassign work.", coverage=True)
        elif row["action"] == "update" and not contact:
            row["title"] = "Obtain constituent contact information"
            row["factors"].append("MISSING_CONTACT")
        if row["risk"].get("followup", {}).get("risk") and not row["risk"]["followup"]["overdue"]:
            row["coverage"] = True
        if row["coverage"]:
            row["factors"].append("SUPERVISOR_COVERAGE")


def rank(row):
    tier = row["tier"]
    if tier == 1:
        main = (row["due"], row["risk"]["hard"]["slack"])
    elif tier == 2:
        main = (row["due"], -row["ratio"])
    elif tier == 3:
        main = (-row["ratio"], row["due"])
    else:
        main = (row["due"],)
    return (tier, *main, PRIORITY[row["priority"]], "CM_MONITORED" not in row["factors"],
            "CM_REFERRAL" not in row["factors"], -row["deferrals"], row["created"],
            row["case"], row["task"] or 0, row["key"])

