"""Integrated synthetic acceptance scenarios. No network or office database."""
from datetime import datetime, timedelta, timezone as tz
from unittest.mock import patch
from uuid import UUID

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone
from rest_framework.test import APITestCase

from api.models import Channel, Conversion
from care.clocks import calculate
from care.engine import evaluate
from care.models import SchedulingPolicy
from cases import models as m
from cases.services import create_case
from correspondence.followups import business_due, describe
from correspondence.models import Association, Message, Outreach, Thread

DAY = timedelta(days=1)
TUE = datetime(2026, 12, 8, 15, tzinfo=tz.utc)


class Integrated(APITestCase):
    @classmethod
    def setUpTestData(cls):
        def profile(name, group="liaison"):
            user = get_user_model().objects.create_user(name, first_name=name)
            user.groups.add(Group.objects.get(name=group))
            return m.StaffProfile.objects.create(user=user, display_title=group)
        cls.lead = profile("Cove", "supervisor")
        cls.part = profile("Vale")
        cls.peer = profile("Brook")
        cls.category = m.CaseCategory.objects.create(name="Example repairs")
        cls.agency = m.Agency.objects.create(name="Cove Works", abbreviation="CW")
        cls.policy = SchedulingPolicy.objects.last()
        for day in (-1, 1, 2, 6, 8, 9, 13, 15, 16):
            start = TUE+day*DAY
            cls.part.shifts.create(starts_at=start, ends_at=start+timedelta(hours=3),
                                    available_minutes=0 if day == 8 else 120)

    def login(self, p):
        self.client.force_authenticate(p.user)

    def post(self, path, code=200, **data):
        res = self.client.post("/api/"+path+"/", data, format="json")
        self.assertEqual(res.status_code, code, (path, res.data))
        return res.data

    def get(self, path, code=200):
        res = self.client.get("/api/"+path)
        self.assertEqual(res.status_code, code, path)
        return res.data

    def setUp(self):
        self.login(self.part)
        self.person = self.post("constituents", 201, first_name="Birch", last_name="Fiction",
                                preferred_language="English")["id"]
        self.case = self.new()
        self.path = f"cases/{self.case.pk}/"
        self.n = 0

    def new(self, title="Walkway"):
        data = self.post("cases", 201, title=title, description="Example path",
                         primary_constituent=self.person, category=self.category.pk)
        return m.Case.objects.get(pk=data["id"])

    def assign(self, p):
        return self.post(self.path+"assign", 201, staff=p.pk, reason="Intake")["id"]

    def inquiry(self, agency=None):
        self.n += 1
        data = dict(inbound=False, inquiry=True, subject="Survey", agency=(agency or self.agency).pk,
                    correspondent="agency@office.test", body="Inspect the fictional ramp",
                    client_id=str(UUID(int=self.n)))
        self.draft = data
        pk = self.post("mail", **data)["id"]
        self.thread = f"mail/{pk}/"
        self.post(self.thread+"link", revision=1, case=self.case.pk)
        w = Outreach.objects.get(message__thread_id=pk)
        self.window = f"mail/followups/{w.pk}"
        return w

    def reply(self, kind):
        self.n += 1
        self.response = dict(client_id=str(UUID(int=self.n)), inbound=True,
                             body="Fictional proof requested" if kind == "documents" else "Inspection finished")
        self.post(self.thread+"reply", **self.response)
        msg = Message.objects.get(client_id=self.response["client_id"])
        self.post(self.window, operation="review", message=msg.pk, kind=kind)
        return msg.reviews.get()

    def clocks(self):
        return calculate(self.case, self.policy, timezone.now()+DAY)

    def task(self):
        return self.case.tasks.create(staff=self.part, title="Check site", task_type="other",
                                      estimated_minutes=15, due_at=timezone.now()+3*DAY)

    def discussion(self):
        return self.post("messages", 201, channel=Channel.objects.first().pk,
                         body="Council Member asks about ramp", case=self.case.pk)["id"]

    def test_d01_lifecycle(self):
        receipt = self.assign(self.part)
        self.post(self.path+"open", reason="Start work")
        before = self.clocks()
        w = self.inquiry()
        review = self.reply("resolution")
        self.assertIsNone(Outreach.objects.get().ended_at)
        self.assertEqual(self.get(self.path)["status"], "open")
        for key in ("review", "constituent"):
            self.assertEqual(before[key]["source"], self.clocks()[key]["source"])
        self.assertTrue(self.clocks()["agencies"][0]["response"]["source"])
        self.post(self.window, operation="resolve", review=review.pk, action="Inspected repair")
        self.post(self.path+"close", reason="Reviewed", outcome="resolved", outcome_evidence_note="Repair log")
        w.refresh_from_db()
        self.assertEqual(w.evidence_id, review.message_id)
        self.assertEqual(self.case.ownerships.get(pk=receipt).staff, self.part)
        self.assertEqual(self.get(self.path+"history/?type=activities")["count"], 2)
        self.assertEqual(set(self.case.activities.values_list("evidence", flat=True)), {"response", "outreach"})
        self.assertEqual(self.case.status_events.get(to_status="closed").outcome_evidence_note, "Repair log")
        self.assertFalse(self.clocks()["agencies"])

    def test_d02_dates_and_repeated_outreach(self):
        self.assign(self.part)
        sent = TUE-4*DAY
        field = Message._meta.get_field("sent_at")
        with patch.object(field, "get_default", return_value=sent):
            w = self.inquiry()
        self.assertEqual(w.due.isoformat(), "2026-12-11")
        for hour, state in [(4, "today"), (5, "overdue")]:
            at = datetime(2026, 12, 12, hour, tzinfo=tz.utc)
            with patch("django.utils.timezone.now", return_value=at):
                self.assertEqual(self.get("mail/followups/")[0]["state"], state)
        with patch.object(field, "get_default", return_value=TUE+6*DAY):
            self.post(self.window, operation="send", body="Please check again", client_id=str(UUID(int=20)))
        current = Outreach.objects.get(ended_at=None)
        self.assertEqual(current.due, business_due(current.message.sent_at))
        self.assertEqual(current.due.isoformat(), "2026-12-21")
        task = self.task()
        self.post(f"tasks/{task.pk}/defer", revised_due=(task.due_at+DAY).isoformat(), reason="Weather")
        self.assertEqual(task.deferrals.get().previous_due, task.due_at)
        self.post(f"messages/{self.case.ownerships.get().pk}/ack", confirm=True)
        with patch("django.utils.timezone.now", return_value=current.message.sent_at+19*DAY):
            for _ in range(2):
                self.assertEqual([r["state"] for r in self.get("mail/followups/") if not r["ended"]], ["overdue"])
        self.assertEqual(Outreach.objects.get(ended_at=None).due, current.due)

    def test_d03_tuesday(self):
        self.login(self.lead)
        self.case.priority = "high"
        self.case.save()
        with patch("django.utils.timezone.now", return_value=TUE):
            key = self.assign(self.part)
            self.assertTrue(self.get("messages/")["notices"][0]["urgent"])
            self.login(self.part)
            self.assertFalse(self.get("messages/summary/")["working"])
        with patch("django.utils.timezone.now", return_value=TUE+DAY):
            self.assertEqual(self.get("messages/summary/"), dict(pending=1, outside=1, working=True))
            item = self.case.ownerships.get()
            self.assertEqual(item.expected_shift, TUE+DAY)
            self.assertIsNone(item.acknowledged_at)
            self.post(f"messages/{key}/ack", confirm=True)
            self.assertEqual(self.get("messages/summary/")["pending"], 0)

    def test_d04_documents(self):
        self.assign(self.part)
        w = self.inquiry()
        review = self.reply("documents")
        choice = dict(operation="approve", review=review.pk, action="Collect proof",
                      planned=(timezone.now()+3*DAY).date().isoformat())
        self.post(self.window, **choice)
        self.post(self.window, 400, **choice)
        review.refresh_from_db()
        self.assertEqual(self.case.tasks.get(), review.task)
        self.assertEqual(review.task.dependency_id, w.dependency_id)
        self.assertEqual(review.task.status, "pending")
        self.assertIn(review.message.body, str(self.get(self.thread)))
        self.assertIsNone(self.clocks()["constituent"]["source"])
        self.post(f"tasks/{review.task_id}/complete")
        self.assertEqual(self.case.tasks.get().status, "completed")
        self.assertIsNone(Outreach.objects.get().ended_at)

    def test_d05_independent(self):
        first = self.inquiry()
        second = self.inquiry(m.Agency.objects.create(name="Bay Works", abbreviation="BW"))
        r = self.reply("resolution")
        self.post(self.window, operation="resolve", review=r.pk, action="Confirmed")
        self.assertEqual(Outreach.objects.get(ended_at=None), first)
        for w in (first, second):
            self.assertEqual(w.due, business_due(w.message.sent_at))
        self.assertEqual(self.clocks()["agencies"][0]["dependency"], first.dependency_id)
        self.assertNotEqual(self.get(self.path)["status"], "closed")

    def test_d06_temporary(self):
        self.assign(self.part)
        task, w = self.task(), self.inquiry()
        absence = timezone.now()+DAY
        self.part.shifts.create(starts_at=absence, ends_at=absence+timedelta(hours=4), available_minutes=0)
        brief = self.get(f"messages/{self.case.pk}/handoff/")
        self.assertIn(task.title, brief["obligations"])
        self.assertIn(str(w.due), brief["deadlines"])
        self.assertIn(w.message.body, brief["correspondence"])
        with patch("django.utils.timezone.now", return_value=absence):
            self.assertFalse(self.get("messages/summary/")["working"])
            self.post(f"messages/{self.discussion()}/convert", confirm=True, kind="cover",
                      staff=self.peer.pk, instruction="Check ramp", deadline=(absence+DAY).isoformat(), **brief)
        item = Conversion.objects.get()
        self.assertEqual(item.previous, self.part)
        self.login(self.peer)
        self.assertEqual(self.get(self.path)["owner"], self.peer.pk)
        self.assertEqual(self.get("mail/followups/")[0]["owner"], str(self.peer))
        self.assertEqual(self.case.tasks.get().staff, self.peer)
        with patch("django.utils.timezone.now", return_value=absence+timedelta(hours=4)):
            self.post(f"messages/{item.ownership_id}/return", confirm=True)
        item.refresh_from_db()
        self.assertEqual(item.handback.staff, self.part)
        self.assertEqual(self.case.tasks.get().staff, self.part)
        self.assertEqual(self.case.tasks.get().due_at, task.due_at)
        self.assertEqual(Outreach.objects.get().due, w.due)

    def test_d07_referral(self):
        key = self.assign(self.part)
        self.login(self.lead)
        msg = self.discussion()
        deadline = timezone.now()+DAY
        self.post(f"messages/{msg}/convert", confirm=True, kind="cm_referral", staff=self.part.pk,
                  instruction="Request report", deadline=deadline.isoformat())
        self.login(self.part)
        self.assertTrue(self.get("messages/")["posts"][0]["unread"])
        self.post(f"messages/{msg}/read")
        self.post(f"messages/{key}/ack", confirm=True)
        row = self.get("messages/")["posts"][0]
        action = row["actions"][0]
        self.assertEqual((row["author"], action["staff"], action["status"]), (self.lead.pk, self.part.pk, "active"))
        self.assertFalse(row["unread"])
        self.assertEqual(Conversion.objects.get().deadline, deadline)
        now = timezone.now()
        self.part.shifts.create(starts_at=now, ends_at=now+DAY, available_minutes=60)
        urgent = self.new("Emergency")
        urgent.priority = "high"
        urgent.save()
        urgent.tasks.create(staff=self.part, title="Immediate", task_type="other", estimated_minutes=10,
                            actionable_at=now, due_at=now, hard_deadline=now+timedelta(minutes=2))
        self.case.tasks.create(staff=self.part, title="Routine", task_type="other", estimated_minutes=10,
                               actionable_at=now, due_at=now+DAY)
        rows = evaluate(m.Case.objects.all(), self.policy, now)[0][self.part.pk]["items"]
        self.assertEqual(rows[0]["case"], urgent.pk)
        self.assertIn("CM_REFERRAL", next(r for r in rows if r["case"] == self.case.pk)["factors"])

    def test_d08_closure(self):
        self.assign(self.part)
        w = self.inquiry()
        task = self.task()
        close = dict(reason="Discretionary closure", outcome="unresolved")
        self.post(self.path+"close", 400, **close)
        self.post(f"tasks/{task.pk}/complete")
        self.post(self.path+"close", 400, **close)
        self.post(self.path+"close", **close, retain_obligations=True)
        self.assertEqual(self.get("mail/followups/")[0]["id"], w.pk)
        self.post(self.path+"reopen", reason="Restart")
        self.assertEqual(self.case.status_events.count(), 3)
        self.assertEqual(Outreach.objects.get(ended_at=None).due, w.due)


    def test_d09_simple_correction(self):
        target = self.new("Correct ramp")
        for case in (self.case, target):
            case.agency_links.create(agency=self.agency, relationship_type="lead")
        w = self.inquiry()
        original = w.message
        self.post(self.thread+"link", 400, revision=1, case=target.pk, reason="Stale")
        self.post(self.thread+"link", revision=2, case=target.pk, reason="Confirmed correct ramp")
        w.refresh_from_db()
        self.assertEqual((w.message_id, w.message.body), (original.pk, original.body))
        self.assertEqual(w.due, business_due(original.sent_at))
        self.assertEqual(w.dependency.case, target)
        self.assertEqual(w.message.activity.case, target)
        self.assertFalse(self.case.activities.exists())
        self.assertEqual(Association.objects.last().previous, self.case)
        self.assertEqual(Association.objects.last().target, target)
        self.assertFalse(self.clocks()["agencies"])
        self.assertEqual(calculate(target, self.policy, timezone.now())["agencies"][0]["followup"]["source"],
                         original.sent_at)
        self.reply("documents")
        self.post(self.thread+"link", 400, revision=4, case=self.case.pk, reason="Unsafe")
        self.assertEqual(Association.objects.count(), 2)

    def test_d09_shared_dependency_blocked(self):
        dest = self.new("Another")
        w = self.inquiry()
        self.post(self.thread+"link", 400, revision=2, case=dest.pk, reason="Ambiguous agency provenance")
        self.assertEqual(w.dependency.case, self.case)
        self.assertEqual(Thread.objects.get().case, self.case)

    def test_d10_retries(self):
        key = self.assign(self.part)
        self.assertEqual(self.assign(self.part), key)
        self.assertEqual(self.case.ownerships.count(), 1)
        self.assertEqual(self.post(f"messages/{key}/ack", confirm=True),
                         self.post(f"messages/{key}/ack", confirm=True))
        w = self.inquiry()
        self.post("mail", **self.draft)
        r = self.reply("documents")
        self.post(self.thread+"reply", **self.response)
        self.assertEqual((Message.objects.count(), self.case.activities.count(), Outreach.objects.count()), (2, 2, 1))
        approve = dict(operation="approve", review=r.pk, action="Check papers",
                       planned=(timezone.now()+DAY).date().isoformat())
        self.post(self.window, **approve)
        self.post(self.window, 400, **approve)
        url = f"messages/{self.discussion()}/convert"
        data = dict(confirm=True, kind="update", staff=self.part.pk,
                    instruction="Request report", deadline=(timezone.now()+DAY).isoformat())
        self.post(url, **data)
        self.post(url, 400, **data)
        self.assertEqual(self.case.tasks.count(), 2)
        self.assertEqual(Outreach.objects.get(), w)

    def test_d11_scope(self):
        key = self.assign(self.part)
        w = self.inquiry()
        msg = self.discussion()
        self.login(self.peer)
        for url in (self.path, self.thread, f"messages/{self.case.pk}/handoff/"):
            self.get(url, 404)
        self.assertFalse(self.get("mail/followups/"))
        self.assertFalse(self.get("messages/")["posts"])
        self.post(self.window, 404, operation="cancel", action="No")
        self.post(f"messages/{key}/ack", 404, confirm=True)
        self.post(f"messages/{msg}/read", 404)
        self.post(f"messages/{key}/return", 404, confirm=True)
        self.login(self.part)
        self.assign(self.peer)
        self.assertNotIn(w.message.body, str(self.get(self.thread)))
        self.assertNotIn(w.message.body, str(self.get("mail/")))
        self.assertFalse(self.get("messages/")["posts"])
        receipt = self.get("messages/")["notices"][0]
        self.assertIsNone(receipt["case"])
        self.assertFalse(receipt["reason"])
        self.assertNotIn(self.case.title, str(receipt))

    def test_d14_neglect(self):
        now = timezone.now()
        key = self.assign(self.part)
        self.case.opened_at = now-180*DAY
        self.case.priority = "low"
        self.case.save()
        for i in range(15):
            create_case(m.Case(primary_constituent=self.case.primary_constituent, category=self.category,
                               title=f"Competing {i}", description="Fictional", priority="high",
                               opened_at=now-7*DAY), created_by=self.part.user)
        self.inquiry()
        self.reply("acknowledgment")
        self.discussion()
        self.post(f"messages/{key}/ack", confirm=True)
        # Evaluate after all imports and messages with an available shift.
        now = timezone.now()+DAY
        self.part.shifts.create(starts_at=now, ends_at=now+timedelta(hours=2), available_minutes=60)
        queues, clocks = evaluate(m.Case.objects.all(), self.policy, now)
        q = queues[self.part.pk]
        self.assertIsNone(clocks[self.case.pk]["review"]["source"])
        row = next(r for r in q["items"] if r["case"] == self.case.pk and r["action"] == "review")
        self.assertEqual(row["bucket"], "selected")
        self.assertGreater(q["totals"]["aging_used"], 0)
        self.post(f"care/cases/{self.case.pk}/acknowledge", key=row["key"])
        self.assertIsNone(self.clocks()["review"]["source"])

    def test_d15_self_then_peer(self):
        w = self.inquiry()
        task = self.task()
        delegated = self.task()
        delegated.staff = self.lead
        delegated.save()
        self.assign(self.part)
        self.assign(self.peer)
        self.assertEqual(self.case.ownerships.count(), 2)
        self.assertEqual(self.case.ownerships.get(ended_at=None).staff, self.peer)
        self.assertEqual(self.case.tasks.count(), 2)
        self.assertEqual(self.case.tasks.get(pk=delegated.pk).staff, self.lead)
        self.assertEqual(self.case.tasks.get(pk=task.pk).staff, self.peer)
        self.assertEqual(self.case.tasks.get(pk=task.pk).due_at, task.due_at)
        self.assertEqual(Outreach.objects.get().due, w.due)
        self.assertEqual(self.case.dependencies.get(), w.dependency)
        self.login(self.peer)
        self.assertEqual(self.get("messages/count/")["pending"], 1)

