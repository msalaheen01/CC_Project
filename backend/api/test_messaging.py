from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from care.clocks import calculate
from care.models import SchedulingPolicy
from cases import models as m
from correspondence.models import Outreach
from .models import Channel, Conversion, Post


class MessagesTest(APITestCase):
    base = "/api/messages/"

    @classmethod
    def setUpTestData(cls):
        call_command("seed_workflows")
        call_command("seed_followups")
        cls.case = m.Case.objects.get(case_number="CHECK-1")
        cls.owner = m.StaffProfile.objects.get(user__username="flow_laurel")
        cls.peer = m.StaffProfile.objects.get(user__username="flow_linden")
        user = get_user_model().objects.create_user("demo-lead")
        user.groups.add(Group.objects.get(name="supervisor"))
        cls.manager = m.StaffProfile.objects.create(user=user, display_title="Supervisor")
        cls.channel = Channel.objects.get(name="General").pk

    def setUp(self):
        self.login(self.owner)
        self.future = (timezone.now()+timedelta(days=4)).isoformat()
        self.root = self.send(channel=self.channel, case=self.case.pk)
        self.action = dict(confirm=True, instruction="Check documents", staff=self.owner.pk)

    def login(self, person):
        self.client.force_authenticate(person.user)

    def post(self, path, expected=200, **data):
        result = self.client.post(self.base+path, data, format="json")
        self.assertEqual(result.status_code, expected, result.data)
        return result.data

    def send(self, **data):
        return self.post("", 201, body="Fictional request", **data)["id"]

    def box(self):
        res = self.client.get(self.base)
        self.assertEqual(res.status_code, 200)
        return res.data

    def convert(self, kind, expected=200, **data):
        return self.post(f"{self.root}/convert/", expected, **(self.action | dict(kind=kind) | data))

    def test_channels_dm_mentions_and_thread(self):
        self.assertEqual(len(self.box()["channels"]), 6)
        self.post("channel/", 403, name="Archive")
        dm = self.send(recipient=self.peer.pk, mentions=[self.peer.pk])
        self.login(self.peer)
        self.assertEqual([p["id"] for p in self.box()["posts"]], [dm])
        self.assertTrue(self.box()["posts"][0]["unread"])
        self.assertEqual(self.box()["posts"][0]["mentions"], [self.peer.pk])
        self.post(f"{dm}/read/")
        self.assertFalse(self.box()["posts"][0]["unread"])
        self.send(parent=dm)
        self.login(self.manager)
        self.assertEqual([p["id"] for p in self.box()["posts"]], [self.root])
        self.post(f"{dm}/read/", 404)
        self.post("channel/", name="Intake")
        self.assertEqual(len(self.box()["channels"]), 7)

    def test_case_link_applies_to_replies(self):
        root = self.send(channel=self.channel)
        reply = self.send(parent=root)
        self.post(f"{root}/link/", 400, case=self.case.pk)
        self.post(f"{root}/link/", case=self.case.pk, confirm=True)
        self.assertEqual(Post.objects.get(pk=reply).case, self.case)
        self.login(self.peer)
        self.assertFalse(self.box()["posts"])
        self.post("", 404, parent=root, body="Unauthorized")
        self.convert("assignment", 404, staff=self.peer.pk)
        self.assertEqual(self.client.get(self.base+f"{self.case.pk}/handoff/").status_code, 404)

    def test_tasks_and_referral(self):
        self.login(self.manager)
        self.convert("task", 400, deadline=self.future, confirm=False)
        self.convert("task", deadline=self.future)
        self.convert("task", 400, deadline=self.future)
        self.assertEqual(self.case.tasks.count(), 1)
        self.convert("update", deadline=self.future)
        self.convert("cm_referral", deadline=self.future)
        referral = Conversion.objects.get(kind="cm_referral")
        self.assertEqual(referral.flag.flag_type, "cm_referral")
        self.assertEqual(referral.post.author, self.owner)
        self.assertEqual(referral.actor, self.manager)
        self.assertEqual(referral.staff, self.owner)
        self.assertEqual(referral.deadline.isoformat(), self.future)
        self.assertEqual(len(self.box()["posts"][0]["actions"]), 3)
        self.assertFalse(self.case.reviews.exists())

    def test_assignment_ack_and_coverage_visibility(self):
        self.case.priority = "high"
        self.case.save()
        self.peer.shifts.all().delete()
        start = timezone.now()+timedelta(days=2)
        self.peer.shifts.create(starts_at=start, ends_at=start+timedelta(hours=3), available_minutes=100)
        self.convert("assignment", 403, staff=self.manager.pk)
        self.convert("assignment", staff=self.peer.pk)
        assignment = self.case.ownerships.get(ended_at=None)
        self.assertTrue(assignment.off_hours)
        self.assertEqual(assignment.expected_shift, start)
        path = f"{assignment.pk}/ack/"
        self.post(path, 404, confirm=True)
        self.assertFalse(self.box()["posts"])
        self.login(self.manager)
        self.assertTrue(any(r["urgent"] and r["id"] == assignment.pk for r in self.box()["notices"]))
        self.login(self.peer)
        self.assertEqual(self.post(path, confirm=True), self.post(path, confirm=True))
        assignment.refresh_from_db()
        self.assertIsNotNone(assignment.acknowledged_at)
        self.assertIsNone(assignment.ended_at)

    def test_handoff_preserves_clocks_and_followups(self):
        now = timezone.now()
        window = Outreach.objects.get(dependency__case=self.case)
        clocks = calculate(self.case, SchedulingPolicy(), now)
        info = self.client.get(self.base+f"{self.case.pk}/handoff/").data
        self.assertIn(str(window.due), info["deadlines"])
        self.assertIn("investigating", info["correspondence"])
        self.convert("cover", staff=self.peer.pk, deadline=self.future, **info)
        ownership = self.case.ownerships.get(ended_at=None)
        self.login(self.peer)
        self.post(f"{ownership.pk}/ack/", confirm=True)
        self.post(f"{ownership.pk}/return/", confirm=True)
        self.assertEqual(self.case.ownerships.get(ended_at=None).staff, self.owner)
        self.assertEqual(Outreach.objects.get(dependency__case=self.case).due, window.due)
        self.assertEqual(calculate(self.case, SchedulingPolicy(), timezone.now())["review"]["source"],
                         clocks["review"]["source"])
        self.assertEqual(calculate(self.case, SchedulingPolicy(), now), clocks)


    def test_summary_rechecks_workday_and_redacts_old_assignment(self):
        from unittest.mock import patch
        self.peer.shifts.all().delete()
        start = timezone.now()+timedelta(days=2)
        for hours, minutes in [(0, 0), (4, 90)]:
            self.peer.shifts.create(starts_at=start+timedelta(hours=hours),
                                    ends_at=start+timedelta(hours=hours+2), available_minutes=minutes)
        self.convert("handoff", staff=self.peer.pk, obligations="Inspection",
                     correspondence="Waiting for report", deadlines="Review Friday")
        self.assertFalse(self.box()["posts"])
        old = next(n for n in self.box()["notices"] if n["ended"])
        self.assertIsNone(old["case"])
        self.assertFalse(old["reason"])
        self.login(self.peer)
        with patch("api.messaging.timezone.now", return_value=start+timedelta(minutes=30)):
            self.assertFalse(self.client.get(self.base+"summary/").data["working"])
        with patch("api.messaging.timezone.now", return_value=start+timedelta(hours=5)):
            summary = self.client.get(self.base+"summary/").data
            self.assertTrue(summary["working"])
            self.assertGreaterEqual(summary["outside"], 1)
        self.assertTrue(any(r["handoff"] == "Inspection" and not r["acknowledged"]
                            for r in self.box()["notices"]))

    def test_demo_repeat_and_counts(self):
        call_command("seed_messages")
        call_command("seed_messages")
        self.assertEqual(m.Case.objects.filter(case_number="TEAM-1").count(), 1)
        result = self.client.get(self.base+"count/").data
        self.assertGreater(result["unread"], 0)
        self.assertGreater(result["pending"], 0)

