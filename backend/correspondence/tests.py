from uuid import uuid4

from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APITestCase

from care.clocks import calculate
from care.models import SchedulingPolicy
from cases.models import Case, StaffProfile
from .models import Message, Thread, Association


class MailTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_workflows")
        cls.staff = StaffProfile.objects.get(user__username="flow_linden")
        cls.other = StaffProfile.objects.get(user__username="flow_laurel")
        cls.a, cls.b, cls.c, cls.hidden = Case.objects.order_by("case_number")

    def setUp(self):
        self.client.force_authenticate(self.staff.user)
        self.base = "/api/mail/"
        self.draft = dict(subject="Loose railing", agency=self.a.agency_links.get().agency_id,
                          correspondent="crew@demo.test", cc=["desk@demo.test"], inbound=True,
                          body="Oak Sample, Ref: SC-22, 311 complaint #333", client_id=str(uuid4()))
        self.url = self.create()

    def create(self, **fields):
        return self.base + str(self.post(self.base, self.draft | fields)["id"]) + "/"

    def post(self, url, data, status=200):
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status, response.data)
        return response.data

    def link(self, case, status=200, **fields):
        return self.post(self.url+"link/", dict(case=case.pk, revision=Thread.objects.get().revision)
                         | fields, status)

    def reply(self, body, inbound=True):
        data = dict(body=body, inbound=inbound, client_id=str(uuid4()))
        self.post(self.url+"reply/", data)
        return data

    def test_timeline_replay_and_clocks(self):
        self.assertEqual(self.client.get(self.url).data["state"], "unmatched")
        self.assertEqual(self.create(), self.url)
        self.assertFalse(Message.objects.exclude(activity=None).exists())
        self.reply("Inspection planned")
        before = calculate(self.a, SchedulingPolicy(), timezone.now())
        self.link(self.a)
        self.assertEqual(Message.objects.exclude(activity=None).count(), 1)
        data = self.reply("Any news?\n> Inspection planned", False)
        self.post(self.url+"reply/", data)
        self.reply("Done\nOn Friday someone wrote:\nAny news?")
        rows = list(Message.objects.exclude(activity=None))
        self.assertEqual([m.activity.detail for m in rows], ["Inspection planned", "Any news?", "Done"])
        self.assertEqual(rows[1].activity.direction, "outbound")
        self.assertEqual(rows[1].responsible, self.staff)
        after = calculate(self.a, SchedulingPolicy(), timezone.now())
        for key in ("review", "constituent"):
            self.assertEqual(before[key]["due"], after[key]["due"])
        self.assertTrue(all(not m.activity.evidence for m in rows))
        self.assertEqual(self.client.get(f"/api/cases/{self.a.pk}/history/?type=activities")
                         .data["results"][0]["mail"], rows[-1].thread_id)

    def test_conflict_hold_and_exclusion(self):
        self.link(self.a)
        self.reply("Ref SC-23")
        self.reply("Checking", False)
        self.assertEqual(self.client.get(self.url).data["state"], "review")
        self.assertEqual(Message.objects.filter(pending=True, activity=None).count(), 2)
        self.link(self.a, reason="Unrelated", exclude=True)
        self.assertEqual(len(Association.objects.last().excluded_ids), 2)
        self.reply("Ref SC-22")
        self.assertIsNotNone(Message.objects.last().activity)
        self.reply("Elm Sample")
        self.assertTrue(Thread.objects.get().paused)

    def test_correction(self):
        self.link(self.b)
        self.link(self.a, 400)
        self.link(self.a, 400, revision=1, reason="Stale")
        self.link(self.a, reason="Wrong case")
        self.assertEqual(Message.objects.get().activity.case, self.a)
        self.assertEqual(Association.objects.last().previous, self.b)
        self.assertEqual(Association.objects.last().actor, self.staff)

    def test_scope(self):
        self.link(self.hidden, 404)
        self.link(self.a)
        self.client.force_authenticate(self.other.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertFalse(self.client.get(self.base).data["threads"])
        self.post(self.url+"link/", dict(case=self.hidden.pk, revision=2), 404)
        self.post(self.url+"read/", dict(unread=False), 404)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get(self.base).status_code, 403)

    def test_ambiguity_history_and_read(self):
        self.b.primary_constituent = self.a.primary_constituent
        self.b.save()
        data = self.client.get(self.url).data
        self.assertEqual(sum("Oak Sample" in c["reasons"] for c in data["choices"]), 2)
        self.assertIsNone(data["linked"])
        self.post(self.url+"read/", dict(unread=False))
        self.assertFalse(Message.objects.get().unread)
        self.link(self.a)
        new = self.create(client_id=str(uuid4()), subject="Update", body="311 #333")
        top = self.client.get(new).data["choices"][0]
        self.assertIn("Reference 311:333", top["reasons"])
        self.assertIn("Previously linked agency sender", top["reasons"])
        self.post(self.base, self.draft | {"correspondent": "desk@example.org"}, 400)

    def test_preconfirmation_reference_and_original(self):
        self.reply("Booked\n-----Original Message-----\nOld correspondence")
        self.link(self.a)
        self.assertIn("Old correspondence", Message.objects.last().body)
        self.assertEqual(Message.objects.last().activity.detail, "Booked")
        self.reply("311 complaint number 555")
        self.assertTrue(Thread.objects.get().paused)
        self.link(self.a, reason="Agency assigned new number")
        self.assertIsNotNone(Message.objects.last().activity)

    def test_transfer_masks_case_and_stops_logging(self):
        from cases.services import assign_owner
        self.link(self.a)
        assign_owner(self.a, staff=self.other, assigned_by=self.staff.user, reason="Transfer")
        self.reply("Site visit")
        self.assertIsNone(Message.objects.last().activity)
        thread = self.client.get(self.url).data
        self.assertEqual(thread["state"], "restricted")
        self.assertIsNone(thread["linked"])
        self.assertNotIn("changes", thread)
        self.link(self.b, 404, reason="No access")
        self.client.force_authenticate(self.other.user)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        activity = Message.objects.first().activity
        self.assertIsNone(self.client.get(f"/api/activities/{activity.pk}/").data["mail"])

    def test_demo(self):
        call_command("seed_correspondence")
        call_command("seed_correspondence")
        self.assertEqual(Thread.objects.count(), 3)
