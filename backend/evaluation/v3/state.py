from types import SimpleNamespace as Row

from ..scenarios import START, DAY
from ..state import Case, Related
from .world import outcome


class EpisodeCase(Case):
    def __init__(self, spec, policy, config, seed):
        super().__init__(spec, policy)
        self.spec, self.cfg, self.seed = spec, config, seed
        self.withdrawals = {self.pk*10+j:t["release"] for j,t in enumerate(spec["tasks"]) if t.get("withdraw")}
        self.episodes = []
        self.attempt = 0
        self.open_episode(spec["day"], spec.get("resolution_ready"))
        if config["timed"]:
            for task in self.pending:
                task.due_at += DAY/6
                if task.hard_deadline:
                    task.hard_deadline += DAY/6

    def open_episode(self, day, ready):
        self.episode = dict(start=day, ready=ready, resolved=None, closed=None, eligible=False,
                            reviewed=False, due_reviewed=False, active_days=0, max_delay=0,
                            terminal_gap=None, terminal_censored=True)
        self.episodes.append(self.episode)
        self.attempt = 0

    def reopen(self, day):
        self.entry = START+day*DAY
        self.status_events.append(Row(from_status="closed", to_status="open", changed_at=self.entry))
        self.last_update = self.last_review = day
        self.open_episode(day, day+2)
        pk = self.pk*10+9
        task = Row(pk=pk, staff_id=self.worker, title="Reopened inquiry", task_type="other",
                   created_at=self.entry, actionable_at=self.entry,
                   due_at=self.entry+2*DAY+(DAY/6 if self.cfg["timed"] else DAY*0),
                   estimated_minutes=self.cfg["minutes"], hard_deadline=None,
                   dependency_id=None, commitment=False, deferrals=Related(),
                   finished=None, flagged=False, inquiry=False)
        self.jobs[pk] = task
        self.pending.append(task)
        self.history.append(dict(day=day, action="reopened", task=pk, minutes=0))

    def resolve(self, day):
        ep = self.episode
        if (self.cfg["lifecycle"] and ep["resolved"] is None and day >= ep["ready"]
                and not self.pending and all(d.resolved_at for d in self.dependencies)):
            ep["resolved"] = day
            self.history.append(dict(day=day, action="resolved", minutes=0))

    def close(self, day):
        ep = self.episode
        if (ep["resolved"] is None or day < ep["resolved"] + self.cfg["closure_lag"]
                or self.pending or any(not d.resolved_at for d in self.dependencies)):
            return False
        ep.update(closed=day, outcome="resolved", rationale="Resolution signal, work and responses complete",
                  terminal_censored=False)
        self.history.append(dict(day=day, action="closed", minutes=0))
        return True

    def start(self, day):
        ep = self.episode
        if ep["closed"] is not None:
            if len(self.episodes) == 1 and self.spec["reopen"] and day == ep["closed"]+3:
                self.reopen(day)
                ep = self.episode
            else:
                return False
        for pk, release in self.withdrawals.items():
            if release == day:
                task = self.jobs[pk]
                task.cancelled = day
                task.reason = "Synthetic request withdrawn before service"
                self.pending.remove(task)
                self.history.append(dict(day=day, action="cancelled", task=pk, reason=task.reason, minutes=0))
        if self.response_day == day:
            self.dependencies[0].resolved_at = START+day*DAY
            self.history.append(dict(day=day, action="agency response", minutes=0))
        self.resolve(day)
        if self.close(day):
            return False
        ep["eligible"] |= day-self.last_review >= self.review_days
        ep["active_days"] += 1
        self.age_start = self.last_update
        self.review_start = self.last_review
        return True

    def perform(self, row, when, worker, action_id):
        action = row["action"]
        evidence = dict(id=action_id, worker=worker, episode=len(self.episodes), day=when,
                        action=action, minutes=row["minutes"], task=row["task"])
        if action in ("review", "bundle"):
            self.episode["reviewed"] = True
            self.episode["due_reviewed"] |= int(when)-self.last_review >= self.review_days
            self.last_review = when
            self.reviews.append(Row(reviewed_at=START+when*DAY))
            evidence.update(assessment="Synthetic case status reviewed", next_action="Check outstanding work")
        if action in ("update", "bundle"):
            result = outcome(self.cfg, self.seed, self.pk, len(self.episodes), self.attempt)
            self.attempt += 1
            evidence.update(contact=result, attempt=self.attempt)
            if result == "confirmed":
                self.last_update = when
                self.activities.append(Row(pk=len(self.activities)+1, occurred_at=START+when*DAY,
                                           direction="outbound", contact_result="reached",
                                           activity_type="staff_action", dependency_id=None, evidence="confirmed"))
        if action not in ("review", "bundle", "update"):
            super().execute(row, when, self.spec["response_lag"], "simulation", 0)
            actual = self.history.pop()
            evidence["action"] = actual["action"]
            if row["task"] and self.jobs[row["task"]].inquiry:
                self.response_day = int(when)+self.spec["response_lag"]
        self.history.append(evidence)

    def finish(self, day):
        # Integrate two line segments if an update occurs partway through a shift.
        if self.last_update != self.age_start:
            split = self.last_update
            self.area += ((split-self.age_start)**2 - (day-self.age_start)**2 + (day+1-split)**2)/2
        else:
            self.area += day-self.last_update+.5
        stop = self.last_review if self.last_review != self.review_start else day+1
        ep = self.episode
        ep["max_delay"] = max(ep["max_delay"], stop-self.review_start-self.review_days)
        self.max_delay = max(self.max_delay, ep["max_delay"])
        ep["terminal_gap"] = day+1-self.last_review
        self.resolve(day)

        if self.cfg["closure_lag"] == 0:
            self.close(day)
