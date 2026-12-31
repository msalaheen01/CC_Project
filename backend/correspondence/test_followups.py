from datetime import datetime, timedelta, timezone as tz
from uuid import uuid4

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from care.engine import evaluate
from care.models import SchedulingPolicy
from cases import models as m
from .followups import business_due, describe
from .models import Message, Outreach, Thread


class FollowupTests(APITestCase):
    base = "/api/mail/followups/"

    @classmethod
    def setUpTestData(cls):
        call_command("seed_workflows")
        cls.staff = m.StaffProfile.objects.get(user__username="flow_linden")
        cls.peer = m.StaffProfile.objects.get(user__username="flow_laurel")
        cls.case = m.Case.objects.get(case_number="FLOW-3")
        cls.agency = cls.case.agency_links.get().agency

    def setUp(self):
        self.client.force_authenticate(self.staff.user)
        self.thread = self.start(self.agency)
        self.window = Outreach.objects.get()
        self.url = self.base + str(self.window.pk) + "/"

    def post(self, path, status=200, **data):
        result = self.client.post(path, data, format="json")
        self.assertEqual(result.status_code, status, result.data)
        return result.data

    def start(self, agency):
        draft = dict(inquiry=True, inbound=False, subject="Site survey", client_id=str(uuid4()),
                     correspondent="agency@fiction.test", body="Please inspect.", agency=agency.pk)
        key = self.post("/api/mail/", **draft)["id"]
        self.post("/api/mail/", **draft)
        thread = f"/api/mail/{key}/"
        self.post(thread+"link/", case=self.case.pk, revision=1)
        return thread

    def response(self, kind):
        data = dict(inbound=True, body="Example reply", client_id=str(uuid4()))
        self.post(self.thread+"reply/", **data)
        self.post(self.url, operation="review", kind=kind, message=Message.objects.last().pk)
        return self.window.reviews.last()

    def test_calendar_and_carry(self):
        friday = datetime(2026, 1, 9, 16, tzinfo=tz.utc)
        for days in (0, 1, 2):
            self.assertEqual(business_due(friday+timedelta(days=days)).isoformat(), "2026-01-16")
        self.window.due = business_due(friday)
        now = friday+timedelta(days=10)
        self.staff.shifts.all().delete()
        self.assertIsNone(describe(self.window, self.staff.user, now)["workday"])
        for offset, minutes in ((0, 0), (2, 90), (5, 60)):
            start = now+timedelta(days=offset)
            self.staff.shifts.create(starts_at=start, ends_at=start+timedelta(hours=2),
                                     available_minutes=minutes)
        for offset, next_day in ((0, 2), (3, 5)):
            row = describe(self.window, self.staff.user, now+timedelta(days=offset))
            self.assertEqual(row["workday"], (now+timedelta(days=next_day)).date())
            self.assertEqual((row["due"], row["overdue"]), (business_due(friday), 3+offset))

    def test_repeat_and_clocks(self):
        policy = SchedulingPolicy.objects.last()
        now = timezone.now()+timedelta(days=10)
        scope = m.Case.objects.filter(pk=self.case.pk)
        before = evaluate(scope, policy, now)[1][self.case.pk]
        self.post(self.thread+"reply/", inbound=False, body="Thank you", client_id=str(uuid4()))
        self.response("acknowledgment")
        self.assertEqual(Outreach.objects.count(), 1)
        self.assertEqual(evaluate(scope, policy, now)[1][self.case.pk], before)
        for _ in range(2):
            current = Outreach.objects.get(ended_at=None)
            data = dict(operation="send", client_id=str(uuid4()), body="Any update?")
            url = self.base+str(current.pk)+"/"
            self.post(url, **data)
            self.post(url, **data)
            current.refresh_from_db()
            self.assertEqual(current.outcome, "followed")
            self.assertEqual(current.evidence.outreach.due, business_due(current.evidence.sent_at))
        self.assertEqual(Outreach.objects.count(), 3)
        queues, times = evaluate(scope, policy, now)
        rows = [r for r in queues[self.staff.pk]["items"] if r["action"] == "followup"]
        self.assertEqual(len(rows), 1)
        for key in ("review", "constituent"):
            self.assertEqual(before[key], times[self.case.pk][key])

    def test_suggestions(self):
        self.response("uncertain")
        self.assertTrue(self.client.get(self.base).data[0]["pending"])
        r = self.response("investigating")
        self.post(self.url, operation="dismiss", review=r.pk)
        self.assertIsNone(Outreach.objects.get().ended_at)
        for kind in ("investigating", "documents"):
            r = self.response(kind)
            data = dict(operation="approve", review=r.pk, action="Edited plan",
                        planned=(timezone.now()+timedelta(days=8)).date().isoformat())
            self.post(self.url, **data)
            self.post(self.url, 400, **data)
            r.refresh_from_db()
            self.assertEqual(r.action, "Edited plan")
        self.assertEqual(self.case.tasks.get(task_type="document_request").pk, r.task_id)
        self.assertEqual(Outreach.objects.get().due, self.window.due)

    def test_resolution_requires_evidence(self):
        r = self.response("progress")
        self.post(self.url, 404, operation="resolve", review=r.pk, action="Check")
        r = self.response("resolution")
        self.assertIsNone(Outreach.objects.get().ended_at)
        self.post(self.url, operation="resolve", review=r.pk, action="Report reviewed")
        self.assertEqual(Outreach.objects.get().evidence, r.message)
        self.case.refresh_from_db()
        self.assertEqual(self.case.status, "open")

    def test_multiple_and_transfer(self):
        agency = m.Agency.objects.create(name="Sample Bridge Crew", abbreviation="SBC")
        self.start(agency)
        self.start(self.agency)
        self.assertEqual(self.case.agency_links.get(agency=agency).relationship_type, "supporting")
        self.assertEqual(self.case.agency_links.get(agency=self.agency).relationship_type, "lead")
        self.assertEqual(Outreach.objects.filter(ended_at=None).count(), 3)
        self.case.ownerships.update(ended_at=timezone.now())
        path = f"/api/cases/{self.case.pk}/assign/"
        for person in (self.staff, self.peer):
            self.post(path, 201, staff=person.pk, reason="Coverage")
            self.assertEqual(Outreach.objects.get(pk=self.window.pk).due, self.window.due)
        self.assertEqual(self.client.get(self.base).data, [])
        self.post(self.url, 404, operation="cancel", action="No access")
        self.client.force_authenticate(self.peer.user)
        rows = self.client.get(self.base).data
        self.assertEqual(len(rows), 3)
        self.assertTrue(all(r["owner"] == str(self.peer) and not r["thread"] for r in rows))
        self.assertEqual(self.client.get(self.thread).status_code, 404)
        self.post(self.url, operation="send", client_id=str(uuid4()), body="Checking back")
        self.assertEqual(Thread.objects.filter(mailbox=self.peer).count(), 1)


    def test_document_handoff_and_pending_review(self):
        review = self.response("documents")
        self.post(self.url, operation="approve", review=review.pk, action="Obtain plan",
                  planned=(timezone.now()+timedelta(days=2)).date().isoformat())
        review.refresh_from_db()
        task = review.task
        due = task.due_at
        self.response("uncertain")
        self.post(self.url, operation="send", client_id=str(uuid4()), body="Request update")
        self.post(f"/api/cases/{self.case.pk}/assign/", 201, staff=self.peer.pk, reason="Cover")
        task.refresh_from_db()
        self.assertEqual((task.staff_id, task.due_at), (self.peer.pk, due))
        self.client.force_authenticate(self.peer.user)
        active = next(r for r in self.client.get(self.base).data if not r["ended"])
        self.assertEqual(len(active["pending"]), 1)

    def test_cancel_and_reject_unrelated_evidence(self):
        self.start(self.agency)
        unrelated = Thread.objects.last()
        self.post(f"/api/mail/{unrelated.pk}/reply/", inbound=True,
                  body="An unrelated response", client_id=str(uuid4()))
        self.post(self.url, 404, operation="review", message=Message.objects.last().pk, kind="resolution")
        self.post(self.url, 400, operation="cancel", action=" ")
        self.post(self.url, operation="cancel", action="Duplicate inquiry")
        self.window.refresh_from_db()
        self.assertEqual(self.window.ended_by, self.staff)
        self.assertEqual(self.window.outcome, "cancelled")
        self.assertEqual(self.window.dependency.resolution_notes, "Duplicate inquiry")
        self.assertEqual(Outreach.objects.filter(ended_at=None).count(), 1)

    def test_demo_is_repeatable(self):
        call_command("seed_followups")
        call_command("seed_followups")
        self.assertEqual(Outreach.objects.filter(dependency__case__case_number__startswith="CHECK-").count(), 2)


    def test_existing_dependency_and_generic_resolution_guard(self):
        dep = self.case.dependencies.create(party="agency", agency=self.agency,
                                            description="Separate permit inquiry")
        self.post(self.thread+"reply/", inquiry=True, existing=dep.pk, inbound=False,
                  client_id=str(uuid4()), body="Can you check the permit?")
        self.assertEqual(dep.windows.count(), 1)
        self.post(f"/api/dependencies/{dep.pk}/resolve/", 400, resolution_notes="Missing evidence")
        self.assertEqual(dep.windows.get().message.activity.dependency_id, dep.pk)

    def test_late_link_preserves_outreach_time(self):
        sent = timezone.now()-timedelta(days=14)
        key = self.post("/api/mail/", inbound=False, inquiry=True, body="Location?",
                        client_id=str(uuid4()), agency=self.agency.pk, subject="Park location",
                        correspondent="park@fiction.test")["id"]
        Message.objects.filter(thread_id=key).update(sent_at=sent)
        self.post(f"/api/mail/{key}/link/", case=self.case.pk, revision=1)
        old = Outreach.objects.get(message__thread_id=key)
        self.assertEqual(old.due, business_due(sent))
        self.assertEqual(describe(old, self.staff.user, datetime.combine(old.due, datetime.min.time(), tz.utc)+timedelta(hours=15))["state"],
                         "today")
        self.post(self.base+str(old.pk)+"/", operation="send", body="Please confirm", client_id=str(uuid4()))
        old.refresh_from_db()
        self.assertGreater(old.evidence.outreach.due, old.due)
        self.assertGreater(describe(old, self.staff.user, timezone.now())["overdue"], 0)

