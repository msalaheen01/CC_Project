"""Synthetic-only allocation experiments. Never invoked by production CARE."""
from .legacy_v1.recommendations import rank


def allocate(rows, available, name, policy, now):
    reserved = available * policy.review_share // 100 if name != "v2B" else 0
    communication = available * policy.update_share // 100 if name != "v2A" else 0
    remaining = available
    chosen = {}
    exceptions = []
    protected = []
    ready = []
    for r in rows:
        r["bucket"] = "blocked" if r["blocked"] else "overflow"
        if not r["blocked"]:
            ready.append(r)

    def take(r):
        nonlocal remaining
        if r["key"] in chosen or r["minutes"] > remaining:
            return False
        chosen[r["key"]] = r
        remaining -= r["minutes"]
        r["bucket"] = "selected"
        return True

    for action, limit in (("review", reserved), ("update", communication)):
        candidates = (r for r in ready if r["action"] == action and r["ratio"] >= 1)
        for r in sorted(candidates, key=lambda r: (-r["ratio"], r["due"], r["key"])):
            if r["minutes"] <= limit and take(r):
                protected.append(r)
                limit -= r["minutes"]

    ordered = sorted(ready, key=lambda r: (r["deadline"] is None, r["deadline"], -r["ratio"], r["key"]))
    served = False
    late = []
    for r in ordered:
        if "hard" not in r["risk"] and not r["commitment"]:
            continue
        if r["deadline"] < now:
            late.append(r)
        elif "hard" in r["risk"]:
            if not served and r["deadline"] == now and r["minutes"] <= available:
                while protected and remaining < r["minutes"]:
                    victim = protected.pop()
                    del chosen[victim["key"]]
                    remaining += victim["minutes"]
                    victim.update(bucket="overflow", displaced=True)
                    exceptions.append(dict(task=r["task"], case=victim["case"], action=victim["action"],
                                           reason="Last opportunity today, no hard deadline served"))
            served = take(r) or served
    for r in ordered:
        if r["commitment"] and r["deadline"] >= now:
            take(r)
    allowance = available // 5
    for r in late:
        if r["minutes"] <= allowance and take(r):
            allowance -= r["minutes"]
    ordinary = sorted((r for r in ready if not r["commitment"] and "hard" not in r["risk"]), key=rank)
    for r in ordinary + late:
        take(r)
    rows[:] = list(chosen.values()) + [r for r in rows if r["bucket"] != "selected"]
    return dict(reserved=reserved, communication=communication, exceptions=exceptions,
                aging_used=sum(r["minutes"] for r in protected if r["action"] == "review"),
                updates=sum(r["minutes"] for r in protected if r["action"] == "update"))

