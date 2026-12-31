from datetime import timedelta
from types import SimpleNamespace as Row
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command, CommandError
from django.db import connection, IntegrityError, transaction
from django.test import SimpleTestCase, TestCase

from cases import models as m
from cases.services import create_case
from cases.workflow import change_task
from . import capacity, engine
from .models import SchedulingPolicy
from .tests import NOW, DAY, HOUR


def at(minutes):
    return NOW + timedelta(minutes=minutes)


def shift(start, end, minutes):
    return Row(starts_at=at(start), ends_at=at(end), available_minutes=minutes)


def job(pk, release, due, minutes, promise=False):
    return Row(pk=pk, actionable_at=at(release), due_at=at(due), estimated_minutes=minutes,
               hard_deadline=None if promise else at(due), commitment=promise)


class WindowTests(SimpleTestCase):
    def test_staggered_deadlines_and_exact_fit(self):
        jobs = [job(1, 60, 100, 25), job(2, 75, 110, 24, True)]
        for size, slack in ((24, 1), (25, 0), (26, -1)):
            jobs[1].estimated_minutes = size
            checks = capacity.feasibility(jobs, [shift(0, 120, 120)], NOW)
            for c in (checks[1]["hard"], checks[2]["commitment"]):
                self.assertTrue(c["individually_feasible"])
                self.assertEqual(c["slack"], slack)
                self.assertEqual(c["workload_deficit"], slack < 0)
                self.assertEqual(c["risk"], slack <= 0)

    def test_partial_shift_absence_and_expiry(self):
        shifts = [shift(-30, 30, 30), shift(30, 60, 0), shift(60, 120, 30)]
        tasks = [job(1, -60, -5, 50), job(2, 10, 90, 26), job(3, 30, 60, 5)]
        checks = capacity.feasibility(tasks, shifts, NOW)
        self.assertTrue(checks[1]["hard"]["overdue"])
        self.assertEqual(checks[1]["hard"]["available"], 0)
        self.assertEqual(checks[2]["hard"]["available"], 25)
        self.assertEqual(checks[2]["hard"]["individual_slack"], -1)
        self.assertEqual(checks[2]["hard"]["slack"], -6)
        self.assertFalse(checks[3]["hard"]["individually_feasible"])

    def test_one_execution_and_disjoint_windows(self):
        task = job(1, 0, 30, 20, True)
        task.hard_deadline = at(40)
        checks = capacity.feasibility([task, job(2, 40, 60, 10)], [shift(0, 60, 60)], NOW)
        self.assertEqual(checks[1]["hard"]["slack"], 20)
        self.assertEqual(checks[2]["hard"]["slack"], 10)

    def test_damaged_schedule(self):
        shifts = [shift(0, 80, 80), shift(10, 20, 5), shift(75, 95, 10),
                  shift(95, 105, 20), shift(105, 120, 15)]
        self.assertEqual(capacity.minutes(shifts[::-1], NOW, at(120)), 15)
        risk = capacity.feasibility([job(1, 0, 120, 16)], shifts, NOW)[1]["hard"]
        self.assertEqual(risk["slack"], -1)


class ServiceTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user("sample_integrity")
        user.groups.add(Group.objects.get(name="liaison"))
        self.person = m.StaffProfile.objects.create(user=user, display_title="Liaison")
        self.case = create_case(m.Case(
            opened_at=NOW-21*DAY, priority="low", title="Fictional path", description="Paving",
            category=m.CaseCategory.objects.create(name="Paths"),
            primary_constituent=m.Constituent.objects.create(first_name="Fable", last_name="Example",
                                                             preferred_language="English")),
            created_by=user)

    def queue(self):
        return engine.evaluate(m.Case.objects.all(), SchedulingPolicy.objects.last(), NOW)[0][self.person.pk]

    def rows(self, action):
        return [r for r in self.queue()["items"] if r["action"] == action]

    def task(self, kind, **values):
        defaults = dict(staff=self.person, title="Example", task_type=kind, created_at=NOW-DAY,
                        actionable_at=NOW, due_at=NOW+2*DAY, estimated_minutes=10)
        return self.case.tasks.create(**{**defaults, **values})

    def test_deferred_review_and_evidence(self):
        task = self.task("case_review", actionable_at=NOW+DAY)
        change_task(task, "defer", actor=self.person.user, reason="Example", revised_due=NOW+3*DAY)
        self.assertEqual([r["task"] for r in self.rows("review")], [None])
        m.CaseTask.objects.filter(pk=task.pk).update(actionable_at=NOW)
        self.assertEqual([r["task"] for r in self.rows("review")], [task.pk])
        with patch("cases.workflow.timezone.now", return_value=NOW):
            change_task(task, "complete", actor=self.person.user)
        self.assertEqual([r["task"] for r in self.rows("review")], [None])
        self.assertFalse(self.case.reviews.exists())

    def test_future_hard_task_keeps_both_obligations_visible(self):
        task = self.task("constituent_update", actionable_at=NOW+DAY, hard_deadline=NOW+2*DAY)
        rows = self.rows("update")
        self.assertEqual([r["task"] for r in rows if r["bucket"] == "blocked"], [task.pk])
        self.assertEqual([r["task"] for r in rows if not r["blocked"]], [None])
        self.assertTrue(all(r["coverage"] for r in rows if r["task"]))

    def test_update_completion_does_not_reset_age(self):
        task = self.task("constituent_update", estimated_minutes=5)
        self.assertEqual([r["task"] for r in self.rows("update")], [task.pk])
        with patch("cases.workflow.timezone.now", return_value=NOW):
            change_task(task, "complete", actor=self.person.user)
        self.assertEqual([r["task"] for r in self.rows("update")], [None])
        self.case.activities.create(summary="Fictional update", activity_type="constituent_update",
                                    direction="outbound", evidence="confirmed", occurred_at=NOW)
        self.assertEqual(self.rows("update"), [])

    def test_agency_matching(self):
        deps = [self.case.dependencies.create(
            party="agency", agency=m.Agency.objects.create(name=f"Fictional {i}", abbreviation=f"F{i}"),
            description="Waiting", created_at=NOW-10*DAY) for i in range(2)]
        task = self.task("agency_follow_up", dependency=deps[0])
        self.task("agency_follow_up", dependency=deps[1], actionable_at=NOW+DAY)
        self.assertCountEqual([(r["dependency"], r["task"]) for r in self.rows("followup")],
                              [(deps[0].pk, task.pk), (deps[1].pk, None)])

    def test_reassigned_and_oversize(self):
        other = m.StaffProfile.objects.create(user=get_user_model().objects.create_user("sample_else"))
        task = self.task("constituent_update", staff=other)
        self.assertEqual([r["task"] for r in self.rows("update")], [None])
        task.staff = self.person
        task.save()
        self.person.shifts.create(starts_at=NOW, ends_at=NOW+HOUR, available_minutes=5)
        rows = self.rows("update")
        self.assertEqual([r["task"] for r in rows if r["bucket"] == "selected"], [None])
        self.assertTrue(all(r["version"] == "1.1" for r in rows))

    @skipUnless(connection.vendor == "sqlite", "SQLite guards")
    def test_insert_and_update_guards(self):
        shifts = self.person.shifts
        shifts.create(starts_at=NOW, ends_at=NOW+HOUR, available_minutes=60)
        next_shift = shifts.create(starts_at=NOW+HOUR, ends_at=NOW+2*HOUR, available_minutes=0)
        with self.assertRaises(IntegrityError), transaction.atomic():
            shifts.filter(pk=next_shift.pk).update(starts_at=at(59))
        with self.assertRaises(IntegrityError), transaction.atomic():
            shifts.filter(pk=next_shift.pk).update(available_minutes=61)
        self.assertEqual(self.queue()["totals"]["available"], 60)

    @skipUnless(connection.vendor == "sqlite", "SQLite guards")
    def test_preexisting_conflict(self):
        # Transactional DDL only in the isolated test DB. TestCase rolls it back.
        with connection.cursor() as cursor:
            cursor.execute("DROP TRIGGER cases_shift_guard_INSERT")
        for _ in range(2):
            self.person.shifts.create(starts_at=NOW, ends_at=NOW+HOUR, available_minutes=60)
        with self.assertRaisesMessage(CommandError, "conflicting shift IDs"):
            call_command("check_shifts")
        totals = self.queue()["totals"]
        self.assertEqual((totals["available"], totals["excluded_shifts"]), (0, 2))

