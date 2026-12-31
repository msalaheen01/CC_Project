"""Observe allocations outside the timed scheduling interval."""
from collections import Counter


def kind(row):
    if "hard" in row["risk"]:
        return "hard"
    if row["commitment"]:
        return "commitment"
    return "other" if row["task"] else row["action"]


def record(rows, budget, stats, day, worker):
    minutes = dict.fromkeys(("hard", "commitment", "review", "update", "followup", "other"), 0)
    excluded = Counter()
    reviews = {}
    omissions = {}
    warnings = []
    expired = late_used = 0
    for r in rows:
        selected = r["bucket"] == "selected"
        hard = r["risk"].get("hard")
        if hard and hard["overdue"]:
            expired += 1
            late_used += selected * r["minutes"]
        if r.get("coverage") or (not selected and r.get("tier", 4) <= 2):
            warnings.append(r["task"] or f'{r["case"]}-{r["action"]}')
        if selected:
            minutes[kind(r)] += r["minutes"]
        else:
            reason = ("blocked" if r["blocked"] else "off" if not budget else
                      "oversize" if r["minutes"] > budget else
                      "emergency" if r.get("displaced") else "outprioritized")
            excluded[reason] += 1
            obligation = r["task"] or f'{r["case"]}-{r["action"]}'
            omissions.setdefault(reason, []).append(obligation)
            if r["action"] == "review":
                reviews[str(r["case"])] = reason
    return dict(day=day, worker=worker, available=budget, unused=budget-sum(minutes.values()),
                **minutes, reserved=stats.get("reserved", 0), aging=stats.get("aging_used", 0),
                communication=stats.get("communication", 0), protected_updates=stats.get("updates", 0),
                exceptions=stats.get("exceptions", []), excluded=excluded, omissions=omissions, skipped=reviews,
                warnings=warnings, expired=expired, late_used=late_used,
                escalations=[r["task"] for r in rows if r["risk"].get("hard", {}).get("risk")])



def totals(days):
    result = {"minutes_"+key:sum(d[key] for d in days)
              for key in ("hard","commitment","review","update","other","followup","unused",
                          "reserved","aging","communication","protected_updates","late_used")}
    for budget, used, unit in (("reserved","aging",10), ("communication","protected_updates",5)):
        result[budget+"_days"] = sum(d[budget]>0 for d in days)
        result[budget+"_spent"] = sum(d[used]>0 and d[budget]-d[used]<unit for d in days)
    return result

