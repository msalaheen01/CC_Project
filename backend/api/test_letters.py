from datetime import datetime, timezone
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from docx import Document
from rest_framework.test import APITestCase

from cases.models import Case, CaseActivity
from cases.services import change_status
from .models import Letter


class LetterTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_letters")
        for username, role in (("editor", "supervisor"), ("reader", "liaison"), ("lead", "supervisor")):
            user = get_user_model().objects.create_user(username)
            user.groups.add(Group.objects.get_or_create(name=role)[0])
            setattr(cls, username, user)

    def setUp(self):
        self.client.force_authenticate(self.editor)
        self.l = Letter.objects.get(case__case_number="TKL-02")
        self.case = self.l.case
        self.base = f"/api/letters/case/{self.case.pk}/"
        self.url = f"/api/letters/{self.l.pk}/"

    def act(self, action, status=200, **extra):
        r = self.client.post(self.url, dict(action=action, serial=self.l.serial, **extra), format="json")
        self.assertEqual(r.status_code, status, r.content)
        self.l.refresh_from_db()
        return r.json()

    def close(self):
        change_status(self.case, to_status="closed", changed_by=self.editor,
                      reason="Support provided", outcome="unresolved")

    def word(self, version=0):
        r = self.client.get(self.url+f"word/{version}/")
        self.assertEqual(r.status_code, 200)
        doc = Document(BytesIO(r.content))
        self.assertEqual(doc.sections[0].page_width.inches, 8.5)
        self.assertEqual(doc.sections[0].page_height.inches, 11)
        return doc.sections[0].header.paragraphs[0].text, "\n".join(p.text for p in doc.paragraphs)

    def test_active_draft_and_clocks(self):
        before = list(CaseActivity.objects.values())
        updated = self.case.updated_at
        draft = self.client.post(self.base, {}, format="json").json()
        self.assertEqual(draft["state"], "Draft")
        self.assertNotIn("facts", draft["content"])
        self.assertFalse(any(m["enabled"] for m in draft["content"]["modules"]))
        self.assertNotIn("activities", self.client.get(self.base).json())
        self.assertFalse(draft["content"]["confirmed"])
        self.act("Finalize", 400)
        header, body = self.word()
        self.assertIn("DRAFT", header)
        self.assertIn(self.l.content["body"].split("\n")[0], body)
        self.assertNotIn("Confidential", body)
        self.assertNotIn("Second scheduling", body)
        self.case.refresh_from_db()
        self.assertEqual(self.case.updated_at, updated)
        self.assertEqual(self.case.status, "open")
        self.assertEqual(list(CaseActivity.objects.values()), before)

    def test_composition(self):
        c = self.l.content
        c["modules"][-1].update(text="Custom sentence.", enabled=True)
        c["modules"].reverse()
        c["modules"][-1]["text"] = "We contacted the office."
        body = self.act("Compose", content=c)["body"]
        self.assertLess(body.index("Custom sentence"), body.index("We contacted"))
        c["modules"][-1]["enabled"] = False
        self.assertNotIn("We contacted", self.act("Compose", content=c)["body"])
        c["body"] = "Manual edits."
        c["address"] = "Fictional address"
        self.act("Save", content=c)
        self.assertEqual(self.l.content["body"], "Manual edits.")
        self.assertIn("Fictional address", self.word()[1])
        self.assertNotEqual(self.case.primary_constituent.addresses.first().address_line_1, c["address"])
        c["facts"] = [{"id": self.case.activities.first().pk}]
        self.act("Save", 400, content=c)
        self.assertEqual(self.client.post(self.url, {"action":"Save", "serial":1}, format="json").status_code, 400)

    def test_review(self):
        self.close()
        self.act("Submit")
        self.act("Finalize", 400)
        self.act("Approve", 403)
        self.client.force_authenticate(self.lead)
        self.act("Request changes", comment="Clarify the date.")
        self.act("Finalize", 400)
        self.client.force_authenticate(self.editor)
        self.act("Submit")
        self.client.force_authenticate(self.lead)
        self.act("Approve")
        self.client.force_authenticate(self.editor)
        c = self.l.content
        c["body"] += " Edited."
        self.assertEqual(self.act("Save", content=c)["review"], "Superseded")
        self.act("Finalize", 400)
        self.act("Withdraw")
        self.act("Finalize")
        self.assertIn("Clarify the date.", str(self.client.get(self.url).json()["history"]))

    def test_versions_and_dates(self):
        self.close()
        c = self.l.content
        c["confirmed"] = False
        self.act("Save", content=c)
        self.act("Finalize", 400)
        c["confirmed"] = True
        self.act("Save", content=c)
        dec = datetime(2027, 1, 1, 4, 59, tzinfo=timezone.utc)
        jan = datetime(2027, 1, 1, 5, tzinfo=timezone.utc)
        Letter.objects.filter(pk=self.l.pk).update(created=dec)
        with patch("django.utils.timezone.now", return_value=jan):
            self.act("Finalize")
        self.act("Save", 400, content=c)
        original = self.word(1)
        self.assertIn("FINALIZED", original[0])
        self.assertIn("have not received confirmation", original[1])
        self.assertEqual(original, self.word())
        self.act("Correct")
        c = self.l.content
        c.update(body="Corrected.", confirmed=True)
        self.act("Save", content=c)
        self.act("Finalize")
        self.assertEqual(original, self.word(1))
        self.assertIn("Corrected.", self.word(2)[1])
        def counts(month):
            return self.client.get("/api/letters/", {"q":"TKL-02","month":month}).json()["counts"]
        self.assertEqual(counts("2026-12")["Drafts created"], 1)
        self.assertEqual(counts("2026-12")["Finalized YTD"], 0)
        self.assertEqual(counts("2027-01")["First finalized"], 1)
        self.assertEqual(counts("2027-02")["First finalized"], 0)
        self.assertEqual(counts("2027-02")["Finalized YTD"], 1)
        self.assertEqual(counts("2028-01")["Finalized YTD"], 0)

    def test_summer_midnight_and_prior_outstanding(self):
        before = datetime(2026, 7, 1, 3, 59, tzinfo=timezone.utc)
        midnight = datetime(2026, 7, 1, 4, tzinfo=timezone.utc)
        Letter.objects.filter(pk=self.l.pk).update(created=before)
        with patch("django.utils.timezone.now", return_value=before):
            june = self.client.get("/api/letters/?q=TKL-02").json()
            self.assertEqual(june["counts"]["Outstanding drafts"], 1)
        with patch("django.utils.timezone.now", return_value=midnight):
            july = self.client.get("/api/letters/?q=TKL-02").json()
            self.assertEqual(july["counts"]["Outstanding drafts"], 0)
            self.assertEqual(july["counts"]["Outstanding (all dates)"], 1)
            self.assertFalse(july["rows"])
        self.act("Submit")
        pending = self.client.get("/api/letters/?q=TKL-02&month=2026-07&all=outstanding").json()
        self.assertEqual(pending["counts"]["Outstanding (all dates)"], 1)
        self.assertEqual([r["id"] for r in pending["rows"]], [self.l.pk])
        self.assertEqual(pending["rows"][0]["state"], "In review")
        self.act("Withdraw")
        self.close()
        with patch("django.utils.timezone.now", return_value=midnight):
            self.act("Finalize")
        self.assertEqual(self.client.get("/api/letters/?q=TKL-02&month=2026-07").json()[
            "counts"]["First finalized"], 1)
        self.assertFalse(self.client.get("/api/letters/?q=TKL-02&all=outstanding").json()["rows"])
        self.act("Correct")
        self.assertEqual(self.client.get("/api/letters/?q=TKL-02").json()["counts"][
            "Outstanding (all dates)"], 1)

    def test_access(self):
        self.act("Submit")
        self.client.force_authenticate(self.lead)
        self.act("Approve", comment="Reviewed.")
        self.client.force_authenticate(self.reader)
        for path in (self.base, self.url, self.url+"word/0/", self.url+"word/1/"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.post(self.base, {}, format="json").status_code, 404)
        self.act("Withdraw", 404)
        log = self.client.get("/api/letters/?all=1&q=TKL").json()
        self.assertFalse(log["rows"])
        self.assertFalse(any(log["counts"].values()))
        self.assertFalse(any(log["options"].values()))
        Case.objects.filter(pk=self.case.pk).update(created_by=self.reader)
        self.act("Withdraw")
        self.act("Submit")
        self.act("Approve", 403)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_demo_and_log(self):
        call_command("seed_letters")
        log = self.client.get("/api/letters/").json()
        self.assertEqual(len(log["rows"]), 5)
        self.assertEqual(list(log["counts"].values()), [5, 2, 1, 2, 2, 3])
        self.assertEqual(len(self.client.get("/api/letters/?state=In+review").json()["rows"]), 1)
        self.url = f"/api/letters/{Letter.objects.get(case__case_number='TKL-03').pk}/"
        self.assertIn("outcome remains unconfirmed", self.word()[1])
