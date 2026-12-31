from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import override_settings
from rest_framework.test import APITestCase

from cases import models as m
from cases.services import create_case, change_status
from cases.workflow import change_task
from .engine import evaluate
from .models import SchedulingPolicy

DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
NOW = datetime(2035, 1, 10, 15, tzinfo=timezone.utc)


class CareTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.person = m.Constituent.objects.create(first_name="Fable", last_name="Example",
                                                  preferred_language="English")
        cls.category = m.CaseCategory.objects.create(name="Example paths")
        cls.user = get_user_model().objects.create_user("sample_care")
        cls.user.groups.add(Group.objects.get(name="liaison"))
        cls.staff = m.StaffProfile.objects.create(user=cls.user, display_title="Liaison")
        cls.policy = SchedulingPolicy.objects.last()

    def setUp(self):
        self.client.force_login(self.user)
        self.case = self.new_case(21, "low")

    def new_case(self, age, priority):
        return create_case(m.Case(opened_at=NOW-age*DAY, priority=priority,
                                   primary_constituent=self.person, category=self.category,
                                   title="Sample path", description="Loose paving"),
                           created_by=self.user)

    def plan(self):
        queues, clocks = evaluate(m.Case.objects.all(), self.policy, NOW)
        return queues[self.staff.pk], clocks.get(self.case.pk)

    def task(self, case=None, **extra):
        fields = dict(staff=self.staff, title="Inspect", task_type="other", created_at=NOW-6*DAY,
                      actionable_at=NOW-DAY, due_at=NOW, estimated_minutes=10)
        return (case or self.case).tasks.create(**{**fields, **extra})

    def shift(self, minutes=60):
        return self.staff.shifts.create(starts_at=NOW, ends_at=NOW+2*HOUR,
                                        available_minutes=minutes)

    def event(self, **values):
        return self.case.activities.create(summary="Sample update", **values)

    def test_aging_missing_contact_and_no_implicit_review(self):
        self.event(activity_type="internal_note", direction="internal", occurred_at=NOW)
        self.event(activity_type="attempted_contact", direction="outbound",
                   contact_result="not_reached", occurred_at=NOW)
        self.event(activity_type="received_correspondence", direction="inbound", occurred_at=NOW)
        queue, clocks = self.plan()
        self.assertEqual(clocks["review"]["ratio"], 1.5)
        self.assertEqual(clocks["constituent"]["ratio"], 3)
        self.assertEqual(queue["items"][0]["reason"], "PRIORITY_AGING")
        self.assertIn("MISSING_CONTACT", queue["items"][1]["factors"])
        self.assertFalse(self.case.tasks.exists())

    def test_independent_agencies_and_proxy(self):
        for i in range(2):
            agency = m.Agency.objects.create(name=f"Example office {i}", abbreviation="EX")
            self.case.dependencies.create(party="agency", agency=agency, description="Waiting",
                                          created_at=NOW-16*DAY)
        one, two = self.case.dependencies.order_by("pk")
        self.event(activity_type="agency_update", direction="inbound", evidence="response",
                   dependency=one, occurred_at=NOW-2*DAY)
        self.event(activity_type="staff_action", direction="outbound", evidence="outreach",
                   dependency=two, occurred_at=NOW-DAY)
        self.event(activity_type="constituent_update", direction="outbound", evidence="proxy",
                   occurred_at=NOW-3*DAY)
        queue, clocks = self.plan()
        a, b = clocks["agencies"]
        self.assertEqual(a["response"]["days"], 2)
        self.assertIsNone(b["response"]["source"])
        self.assertEqual(b["response"]["days"], 16)
        self.assertEqual(b["followup"]["days"], 1)
        self.assertEqual(clocks["constituent"]["evidence"], "proxy")
        self.assertEqual(clocks["constituent"]["days"], 3)
        self.assertEqual([r["dependency"] for r in queue["items"] if r["action"]=="followup"], [one.pk])
        self.task(task_type="agency_follow_up", dependency=one)
        self.assertEqual(sum(r["action"]=="followup" for r in self.plan()[0]["items"]), 1)

    def test_activity_api(self):
        body = dict(case=self.case.pk, activity_type="constituent_update", direction="outbound",
                    evidence="confirmed", contact_result="not_reached", summary="Example", occurred_at=NOW)
        self.assertEqual(self.client.post("/api/activities/", body).status_code, 400)
        body["contact_result"] = "reached"
        self.assertEqual(self.client.post("/api/activities/", body).status_code, 201)
        self.assertEqual(self.plan()[1]["constituent"]["days"], 0)
        self.assertEqual(self.client.post("/api/activities/", dict(body, evidence="response")).status_code, 400)

    def test_reopening_and_explicit_review(self):
        self.case.reviews.create(reviewer=self.staff, assessment="Ready", next_action="Call",
                                 reviewed_at=NOW-10*DAY)
        self.assertEqual(self.plan()[1]["review"]["days"], 10)
        with patch.object(m.CaseStatusEvent._meta.get_field("changed_at"), "get_default", return_value=NOW-DAY):
            closed = change_status(self.case, to_status="closed", reason="Done",
                                   changed_by=self.user, outcome="resolved")
        self.assertEqual(self.plan()[0]["items"], [])
        reopened = change_status(closed, to_status="open", reason="Return", changed_by=self.user)
        reopened.status_events.filter(to_status="open").update(changed_at=NOW-DAY)
        self.assertEqual(self.plan()[1]["review"]["days"], 1)
        self.assertEqual(reopened.reviews.count(), 1)

    def test_part_time_and_absence(self):
        shift = self.shift(40)
        shift.starts_at = NOW-2*HOUR
        shift.save()
        queue = self.plan()[0]
        self.assertEqual(queue["totals"]["available"], 20)
        shift.available_minutes = 0
        shift.save()
        totals = self.plan()[0]["totals"]
        self.assertEqual(totals["selected"], 0)
        self.assertEqual(totals["overflow"], 15)
        self.assertGreater(totals["coverage"], 0)

    def test_deadline_and_shared_slack(self):
        self.shift(60)
        for _ in range(2):
            self.task(estimated_minutes=20, hard_deadline=NOW+HOUR)
        self.task(commitment=True, due_at=NOW-DAY)
        rows = self.plan()[0]["items"]
        self.assertEqual(rows[0]["tier"], 1)
        self.assertEqual(rows[0]["risk"]["hard"]["slack"], -10)
        self.assertTrue(rows[0]["coverage"])
        self.assertTrue(any(r["reason"]=="COMMITMENT_OVERDUE" for r in rows))

    def test_availability_and_deferral(self):
        self.task(actionable_at=NOW+DAY, due_at=NOW+2*DAY)
        task = self.task(hard_deadline=NOW+3*DAY)
        for i in (1, 2):
            change_task(task, "defer", actor=self.user, revised_due=NOW+DAY*i, reason="Waiting")
        rows = [r for r in self.plan()[0]["items"] if r["task"]]
        self.assertEqual(len(rows), 1)
        self.assertIn("REPEATED_DEFERRAL", rows[0]["factors"])
        self.assertEqual(rows[0]["risk"]["hard"]["due"], NOW+3*DAY)
        self.assertEqual(rows[0]["tier"], 1)

    def test_overload_and_deterministic_order(self):
        self.shift(20)
        for index in range(12):
            high = self.new_case(1, "high")
            high.flags.create(flag_type="cm_monitoring", applied_by=self.staff, reason="Report")
            self.task(high, due_at=NOW-DAY)
            self.assertEqual(self.plan()[0]["items"][0]["case"], self.case.pk)
        self.assertEqual(self.plan(), self.plan())
        rows = self.plan()[0]["items"]
        ids = [r["case"] for r in rows if r["task"]]
        self.assertEqual(ids, sorted(ids))
        for _ in range(8):
            self.task(estimated_minutes=10, hard_deadline=NOW)
        totals = self.plan()[0]["totals"]
        self.assertEqual(totals["selected"], 20)
        self.assertGreater(totals["overflow"], 0)
        self.assertGreaterEqual(totals["coverage"], 8)

    def test_reserve_and_release(self):
        self.case.opened_at = NOW-12*DAY
        self.case.save()
        self.event(activity_type="constituent_update", direction="outbound",
                   evidence="confirmed", contact_result="reached", occurred_at=NOW)
        self.shift(50)
        for _ in range(5):
            self.task(due_at=NOW-DAY)
        q = self.plan()[0]
        self.assertEqual(q["totals"]["aging_used"], 10)
        self.assertEqual(next(r for r in q["items"] if r["action"]=="review")["bucket"], "selected")
        self.case.reviews.create(reviewer=self.staff, assessment="Seen", next_action="Visit",
                                 reviewed_at=NOW)
        self.assertEqual(self.plan()[0]["totals"]["remaining"], 0)

    def test_scope_policy_and_preferences(self):
        base = "/api/care/"
        self.assertEqual(self.client.get(base+"workload/").status_code, 403)
        self.assertEqual(self.client.get(base+"daily/?staff=1").status_code, 403)
        self.assertEqual(self.client.post(base+"policy/", {"low_days": 5}).status_code, 403)
        with patch("care.views.evaluation_time", return_value=NOW):
            before = self.client.get(base+"daily/").json()
            self.assertTrue(before["insights"])
            self.client.patch(base+"preferences/", {"insights": False}, format="json")
            after = self.client.get(base+"daily/").json()
            self.assertFalse(after["insights"])
            self.assertEqual(before["items"], after["items"])
            ack = base+f"cases/{self.case.pk}/acknowledge/"
            self.assertEqual(self.client.post(ack, {"key": before["items"][0]["key"]}).status_code, 200)
            self.assertTrue(self.client.get(base+"daily/").json()["items"][0]["acknowledged"])
            self.assertFalse(self.case.reviews.exists())
            with override_settings(CARE_INSIGHTS=False):
                self.assertNotIn("algorithm", self.client.get(base+"daily/").json()["items"][0])
                self.user.groups.add(Group.objects.get(name="administrator"))
                self.assertIn("algorithm", self.client.get(base+"daily/").json()["items"][0])
            self.assertEqual(self.client.get(base+"workload/").status_code, 200)
            self.assertEqual(self.client.post(base+"policy/", {"high_days": 0}).status_code, 400)
            result = self.client.post(base+"policy/", {"low_days": 5})
            self.assertEqual(result.status_code, 201)
            self.assertGreater(result.data["id"], self.policy.pk)
            self.assertEqual(self.client.get(base+"daily/").data["items"][0]["ratio"], 4.2)
        other = get_user_model().objects.create_user("other_example")
        other.groups.add(Group.objects.get(name="liaison"))
        self.client.force_login(other)
        self.assertEqual(self.client.get(base+f"cases/{self.case.pk}/").status_code, 404)
        self.client.logout()
        self.assertEqual(self.client.get(base+"daily/").status_code, 403)


    def test_severe_aging_repeated_deferrals_and_impossible_capacity(self):
        self.case.opened_at = NOW - 140*DAY
        self.case.save()
        self.shift(10)
        deferred = self.task(task_type="case_review", estimated_minutes=10, hard_deadline=NOW+20*DAY)
        for n in range(1, 13):
            change_task(deferred, "defer", actor=self.user, revised_due=NOW+DAY*n,
                        reason="Fictional coverage gap")
            arrival = self.new_case(0, "high")
            self.task(arrival, due_at=NOW)
        queue, clocks = self.plan()
        self.assertEqual(clocks["review"]["ratio"], 10)
        reviews = [r for r in queue["items"] if r["action"] == "review"]
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0]["deferrals"], 12)
        self.assertEqual(reviews[0]["bucket"], "selected")
        self.assertEqual(reviews[0]["risk"]["hard"]["due"], NOW+20*DAY)
        self.task(hard_deadline=NOW, title="Expiring external filing")
        urgent = self.plan()[0]
        self.assertEqual(urgent["items"][0]["tier"], 1)
        review = next(r for r in urgent["items"] if r["action"] == "review")
        self.assertTrue(review["coverage"])
        self.assertEqual(review["bucket"], "overflow")

    def test_future_release_and_terminal_tasks(self):
        self.task(status="cancelled", cancellation_reason="Duplicate")
        self.task(status="completed", completed_at=NOW, completed_by=self.staff)
        self.task(actionable_at=NOW+DAY, due_at=NOW+2*DAY)
        upcoming = self.task(actionable_at=NOW+DAY, due_at=NOW+2*DAY, hard_deadline=NOW+2*DAY)
        queue, _ = self.plan()
        jobs = [r for r in queue["items"] if r["task"]]
        self.assertEqual([r["task"] for r in jobs], [upcoming.pk])
        self.assertEqual(jobs[0]["bucket"], "blocked")
        self.assertTrue(jobs[0]["coverage"])

