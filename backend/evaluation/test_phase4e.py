"""Phase 4E probes with approved 1.1 regressions. Original preserved in docs/audit."""
from datetime import timedelta
from types import SimpleNamespace as Row

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import SimpleTestCase
from rest_framework.test import APITestCase

from care import capacity, engine
from .legacy_v1 import capacity as legacy
from care.models import SchedulingPolicy
from cases import models as m
from cases.services import create_case
from cases.workflow import change_task, save_shift
from . import adapters, metrics, runner, variants
from .scenarios import DAY, START, SCENARIOS, VARIANTS, generate, validate
from .state import Case


class LabAudit(SimpleTestCase):
    policy = Row(pk=1, review_share=20, update_share=10, **adapters.parameters())

    def fixture(self):
        config = validate(dict(initial=1, incoming=0, intensity=1, staff=2,
                               part_time=0, absence=0, days=28, runs=1))
        events = generate(config, 4100)
        spec = events["cases"][0]
        spec.update(worker=0, opened=-14, priority="low")
        spec["tasks"][0].update(inquiry=False, minutes=10, hard=2, due=1)
        return config, events

    def test_active_after_last_task(self):
        config, events = self.fixture()
        run = runner.simulate(events, "CARE", config, self.policy)
        self.assertEqual(run["timeline"][0]["outstanding"], 0)
        self.assertEqual(run["timeline"][-1]["cases"], 1)
        self.assertTrue(any(h["day"] > 14 and h["action"] == "update"
                            for h in run["cases"][0]["history"]))

    def test_independent_clocks_and_success(self):
        _, events = self.fixture()
        case = Case(events["cases"][0], self.policy)
        for day in (0, 7, 14):
            rows, _, _, _ = adapters.schedule([case], "CARE", events["shifts"][0], day, self.policy)
            update = next(r for r in rows if r["action"] == "update")
            case.execute(update, day, 1, "CARE", 1)
            self.assertEqual(case.last_review, -14)
            self.assertEqual(case.last_update, day)
            self.assertEqual(case.activities[-1].contact_result, "reached")
            self.assertEqual(case.activities[-1].evidence, "confirmed")
        review = next(r for r in rows if r["action"] == "review")
        case.execute(review, day, 1, "CARE", 2)
        self.assertEqual(sum(h["minutes"] for h in case.history[-2:]), 15)

    def test_backfill(self):
        for name in VARIANTS:
            for ordinary in (0, 80):
                rows = [dict(key=str(i), action="task", commitment=False, risk={"hard": {}},
                             deadline=START-DAY, minutes=20, ratio=2, blocked=False) for i in range(5)]
                if ordinary:
                    rows.append(dict(key="other", action="task", commitment=False, risk={},
                                     deadline=None, minutes=ordinary, ratio=1, blocked=False,
                                     tier=4, due=START, priority="low", factors=[], deferrals=0,
                                     created=START, case=1, task=6))
                variants.allocate(rows, 100, name, self.policy, START)
                self.assertEqual(sum(r["minutes"] for r in rows if r["risk"]
                                     and r["bucket"] == "selected"), 100-ordinary)

    def test_mix(self):
        jobs = [job for scenario in SCENARIOS for seed in range(5100, 5120)
                for case in generate(validate(dict(scenario=scenario)), seed)["cases"]
                for job in case["tasks"]]
        self.assertEqual((len(jobs), sum(j["hard"] is not None for j in jobs),
                          sum(j["promise"] for j in jobs)), (45480, 11293, 13901))
        self.assertFalse(any(j["promise"] and j["hard"] is not None for j in jobs))

    def test_order_without_service_demand(self):
        _, events = self.fixture()
        spec = events["cases"][0]
        job = spec["tasks"][0]
        case = Case(dict(spec, opened=0, tasks=[dict(job, hard=1), job]), self.policy)
        for name in ("CARE", *VARIANTS):
            rows, _, _, _ = adapters.schedule([case], name, dict(actual=[10]*10, planned=[10]*10),
                                               2, self.policy)
            self.assertEqual(len(rows), 2)
            self.assertEqual([r["task"] for r in rows if r["bucket"] == "selected"],
                             [10 if name == "CARE" else 11])

    def test_relative_age(self):
        _, events = self.fixture()
        spec = events["cases"][0]
        low = Case(dict(spec, tasks=[], opened=-21), self.policy)
        high = Case(dict(spec, tasks=[], opened=-5, id=2, priority="high"), self.policy)
        calendar = dict(actual=[10]*8, planned=[10]*8)
        for name in ("v2A", "v2C"):
            rows, _, _, _ = adapters.schedule([low, high], name, calendar, 0, self.policy)
            reviews = [r for r in rows if r["action"] == "review"]
            self.assertEqual([r["case"] for r in reviews if r["bucket"] == "selected"], [1])
            # A 50-minute shift gives one protected review. Inspect the protected first pick.
            rows, _, _, _ = adapters.schedule([low, high], name, dict(actual=[50]*8, planned=[50]*8),
                                               0, self.policy)
            self.assertEqual((rows[0]["action"], rows[0]["case"]), ("review", 2))

    def test_absence_and_censoring(self):
        config, events = self.fixture()
        events["shifts"][0]["actual"] = [0]*36
        run = runner.simulate(events, "CARE", config, self.policy)
        self.assertGreater(run["staff"][1]["available"], 0)
        self.assertEqual(run["staff"][1]["actions"], 0)
        self.assertEqual(run["metrics"]["mean_late"], 26)
        case = Case(events["cases"][0], self.policy)
        self.assertEqual(metrics.deadline_lags([case], 10), [8])
        case.pending[0].finished = 9
        self.assertEqual(metrics.deadline_lags([case], 28), [7])

    def test_overlapping_windows(self):
        def at(minutes):
            return START + timedelta(minutes=minutes)

        def job(pk, release, due, size):
            return Row(pk=pk, actionable_at=at(release), hard_deadline=at(due),
                       due_at=at(due), estimated_minutes=size, commitment=False)

        shift = Row(starts_at=START, ends_at=at(120), available_minutes=120)
        jobs = [job(1, 60, 100, 35), job(2, 75, 110, 30)]
        self.assertEqual(capacity.minutes([shift], at(60), at(110)), 50)
        checks = capacity.feasibility(jobs, [shift], START)
        old = legacy.feasibility(jobs, [shift], START)
        self.assertEqual([old[i]["hard"]["slack"] for i in (1, 2)], [5, 5])
        self.assertFalse(any(c["hard"]["risk"] for c in old.values()))
        for i in (1, 2):
            check = checks[i]["hard"]
            self.assertEqual(check["individual_slack"], 5)
            self.assertEqual(check["slack"], -15)
            self.assertEqual((check["window_start"], check["window_end"]), (at(60), at(110)))
            self.assertTrue(check["risk"])
        self.assertEqual(checks, capacity.feasibility(jobs[::-1], [shift], START))


class OfficeAudit(APITestCase):
    def setUp(self):
        def profile(name):
            user = get_user_model().objects.create_user(name)
            user.groups.add(Group.objects.get(name="liaison"))
            return m.StaffProfile.objects.create(user=user, display_title="Liaison")

        self.creator, self.other = profile("fictional_creator"), profile("fictional_other")
        self.client.force_login(self.creator.user)
        self.case = create_case(m.Case(
            opened_at=START-21*DAY, priority="low", title="Fictional path", description="Paving",
            category=m.CaseCategory.objects.create(name="Paths"),
            primary_constituent=m.Constituent.objects.create(first_name="Fable", last_name="Example",
                                                             preferred_language="English")),
            created_by=self.creator.user)

    def queue(self):
        return engine.evaluate(m.Case.objects.all(), SchedulingPolicy.objects.last(), START)[0]

    def test_future_update_and_deferral(self):
        def updates():
            q = self.queue()[self.creator.pk]
            self.assertEqual(q["totals"]["updates_due"], 1)
            return [r for r in q["items"] if r["action"] == "update"]

        self.assertEqual(len(updates()), 1)
        task = self.case.tasks.create(staff=self.creator, title="Call", task_type="constituent_update",
                                      created_at=START-DAY, actionable_at=START+DAY,
                                      due_at=START+2*DAY, estimated_minutes=5)
        self.assertEqual([r["task"] for r in updates()], [None])
        task.actionable_at = START
        task.save()
        change_task(task, "defer", actor=self.creator.user, reason="Fictional", revised_due=START+3*DAY)
        self.assertEqual([r["task"] for r in updates()], [task.pk])
        self.assertEqual(updates()[0]["reason"], "CONSTITUENT_INFORMATION_AGE")

    def test_creator_scope_and_transfer(self):
        url = f"/api/care/cases/{self.case.pk}/"
        self.assertTrue(self.queue()[self.creator.pk]["items"])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get("/api/care/workload/").status_code, 403)
        assign = f"/api/cases/{self.case.pk}/assign/"
        self.assertEqual(self.client.post(assign, {}).status_code, 400)
        response = self.client.post(assign, {"staff": self.other.pk, "reason": "Coverage"})
        self.assertEqual(response.status_code, 201)
        self.assertFalse(self.queue()[self.creator.pk]["items"])
        self.assertEqual(self.client.get(url).status_code, 404)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.case.ownerships.create(staff=self.creator, assigned_by=self.creator.user, reason="Duplicate")

    def test_missing_creator_profile(self):
        self.creator.delete()
        self.assertTrue(self.queue()[None]["items"])
        self.assertTrue(all(r["blocked"] for r in self.queue()[None]["items"]))
        self.assertEqual(self.client.get("/api/care/daily/").data["items"], [])

    def test_shift_validation_boundary(self):
        values = dict(staff=self.creator, starts_at=START, ends_at=START+timedelta(hours=1),
                      available_minutes=60)
        save_shift(**values)
        with self.assertRaises(ValidationError):
            save_shift(**values)
        if connection.vendor == "sqlite":
            with self.assertRaises(IntegrityError), transaction.atomic():
                m.WorkShift.objects.create(**values)
            self.assertEqual(self.queue()[self.creator.pk]["totals"]["available"], 60)
        else:
            m.WorkShift.objects.create(**values)
            self.assertEqual(self.queue()[self.creator.pk]["totals"]["available"], 0)

