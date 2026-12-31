"""Mutable state is private to one seed and policy. No model instances are saved."""
from types import SimpleNamespace as Row
from .scenarios import DAY, START


class Related(list):
    def all(self):
        return self


class Case:
    def __init__(self, data, policy):
        self.pk = data["id"]
        self.worker = data["worker"]
        self.priority = data["priority"]
        self.title = self.case_number = f"LAB-{self.pk}"
        self.opened_at = START + data["opened"]*DAY
        self.entry = START + data["day"]*DAY
        self.status_events, self.reviews, self.activities = Related(), Related(), Related()
        self.flags = Related([Row(flag_type="cm_monitoring", removed_at=None)] if data["monitored"] else [])
        self.primary_constituent = Row(contacts=Related([Row(is_active=True, value="synthetic")]))
        self.dependencies = Related()
        self.jobs = {}
        self.review_days = getattr(policy, self.priority+"_days")
        self.last_review = self.last_update = data["opened"]
        self.intervals, self.followups, self.history = [], [], []
        self.max_delay = self.area = self.peak_age = self.overdue_days = 0
        self.response_day = self.last_contact = None
        for j, spec in enumerate(data["tasks"]):
            pk = self.pk*10+j
            self.jobs[pk] = Row(
                pk=pk, staff_id=self.worker, title="Agency inquiry" if spec["inquiry"] else "Case task",
                task_type="other", created_at=self.entry, actionable_at=START+spec["release"]*DAY,
                due_at=START+spec["due"]*DAY, estimated_minutes=spec["minutes"],
                hard_deadline=START+spec["hard"]*DAY if spec["hard"] is not None else None,
                dependency_id=None, commitment=spec["promise"], deferrals=Related(),
                finished=None, flagged=False, inquiry=spec["inquiry"])
        self.pending = list(self.jobs.values())

    def begin(self, day):
        if self.response_day == day:
            self.dependencies[0].resolved_at = START+day*DAY
            self.history.append(dict(day=day, action="agency response", minutes=0))
        self.max_delay = max(self.max_delay, day-self.last_review-self.review_days)
        self.peak_age = max(self.peak_age, day-self.last_update)

    def execute(self, row, day, response_lag, name, position):
        action = row["action"]
        now = START+day*DAY
        if row["task"]:
            job = self.jobs[row["task"]]
            job.finished = day
            self.pending.remove(job)
            if job.inquiry:
                action = "inquiry"
                self.dependencies.append(Row(pk=self.pk, agency_id=self.pk, party="agency",
                                             description="Awaiting report", created_at=now, resolved_at=None))
                self.last_contact = day
                self.response_day = day + response_lag
        elif action == "review":
            self.intervals.append(day-self.last_review)
            self.last_review = day
            self.reviews.append(Row(reviewed_at=now))
        elif action == "update":
            self.last_update = day
        elif action == "followup":
            self.followups.append(day-self.last_contact)
            self.last_contact = day
        if action in ("followup", "update"):
            self.activities.append(Row(pk=len(self.activities)+1, occurred_at=now, direction="outbound",
                                       contact_result="reached", activity_type="staff_action",
                                       dependency_id=self.pk if action=="followup" else None,
                                       evidence="outreach" if action=="followup" else "confirmed"))
        self.history.append(dict(day=day, action=action, minutes=row["minutes"], rank=position,
                                 reason=row["reason"] if name=="CARE" else name, task=row["task"]))

    def finish_day(self, day, policy):
        age = day-self.last_update
        self.area += age+.5
        self.peak_age = max(self.peak_age, age+1)
        self.overdue_days += age >= policy.constituent_days
        self.max_delay = max(self.max_delay, day+1-self.last_review-self.review_days)

