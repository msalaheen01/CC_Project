from rest_framework.test import APITestCase
from django.contrib.auth.models import Group

from cases.services import assign_owner, change_status
from . import test_intelligence as fixtures
from .models import Post


class AnalyticsTests(APITestCase):
    url = "/api/intelligence/"
    setUp = fixtures.IntelligenceTests.setUp
    create = fixtures.IntelligenceTests.create
    search = fixtures.IntelligenceTests.search

    def post(self, path, code=200, **data):
        response = self.client.post(path, data, format="json")
        self.assertEqual(response.status_code, code, response.content)
        return response.json()

    def ask(self, text, code=200):
        response = self.post(self.url+"question/", code, question=text)
        return response["filters"] if code == 200 else None

    def start(self, code=200, reviewer=0):
        params = dict(query="oven", question="How many oven complaints?")
        return self.post("/api/findings/", code, filters=params, reviewer=reviewer,
                         token=self.search(**params)["token"])

    def test_questions(self):
        self.assertEqual(self.ask("How many kitchen-related cases have we received at Maple Houses?"),
                         dict(address="maple houses", query="kitchen"))
        self.assertEqual(self.ask("Show unresolved heating complaints from the last three months."),
                         dict(query="heating", unresolved="1", start="2024-10-12", end="2025-01-12"))
        self.assertEqual(self.ask("Which buildings have the most elevator complaints?"), dict(query="elevator"))
        self.assertEqual(self.ask("How many fictional housing cases have overdue agency follow-ups?"),
                         dict(category=str(self.category.pk), agency="1"))
        assign_owner(self.case, staff=self.user.staffprofile, assigned_by=self.user, reason="Test")
        self.assertEqual(self.ask("Cases assigned to test_intel"), dict(staff=str(self.user.staffprofile.pk)))
        for text in ("recent cases", "open or closed heating cases", "cases assigned to nobody",
                     "cases at Elm or Oak", "cases since yesterday"):
            self.ask(text, 400)

    def test_locations_and_dates(self):
        self.person.addresses.create(address_line_1="1 East Road", valid_from=self.now.date(),
                                     city="Bay", state="NY", postal_code="00000")
        self.create(issue_location="10 Elm Street Annex", opened_at=self.now.replace(day=1,hour=2))
        self.assertEqual(self.search(address="1 East Rd")["counts"]["total"], 0)
        self.assertEqual(self.search(address="10 Elm St")["counts"]["total"], 1)
        self.assertEqual(self.search()["groups"]["Opened by month"], [["2024-12",1],["2025-01",1]])

    def test_review(self):
        missed = self.create(title="Replacement", description="Cooking appliance failure")
        r = self.start()
        url = f"/api/findings/{r['id']}/"
        self.assertEqual(self.client.get(url+"export/").status_code, 400)
        data = dict(revision=1, excluded=[self.case.pk], notes="Private detail", number=missed.case_number)
        saved = self.post(url, **data)
        self.assertEqual(saved["included"], [missed.pk])
        self.assertEqual(saved["added"], [missed.pk])
        self.post(url, 400, **data)
        frozen = self.post(url, revision=2, excluded=[self.case.pk], notes="Private detail", finish=True)
        self.assertFalse(frozen["changed"])
        self.post(url, 403, **data)
        change_status(missed, to_status="closed", changed_by=self.user, reason="Example", outcome="resolved")
        exported = self.client.get(url+"export/").json()
        self.assertTrue(exported["changed"])
        self.assertEqual(exported["counts"]["closed"], 0)
        for secret in ("Private detail", missed.case_number, "Mira", "oven"):
            self.assertNotIn(secret, str(exported))
        self.assertFalse(self.case.reviews.exists())
        assign_owner(self.case, staff=self.other.staffprofile, assigned_by=self.user, reason="Transfer")
        for path in (url, url+"export/"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertFalse(self.client.get("/api/findings/").json()["reports"])
        self.post(url, 404, **data)

    def test_assignment_and_integrity(self):
        other = self.other.staffprofile.pk
        self.start(400, other)
        self.other.groups.add(Group.objects.get_or_create(name="supervisor")[0])
        report = self.start(reviewer=other)
        self.assertFalse(report["editable"])
        self.assertTrue(Post.objects.filter(recipient_id=other).exists())
        url = f"/api/findings/{report['id']}/"
        data = dict(revision=1, notes="", excluded=[])
        self.post(url, 403, **data)
        self.client.force_authenticate(self.other)
        self.post(url, 400, **data, number="UNKNOWN")
        self.assertEqual(self.post(url, **data)["status"], "In review")
        self.other.groups.clear()
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_paginated_review_and_residence_change(self):
        address = self.person.addresses.create(address_line_1="44 Willow", valid_from=self.now.date(),
                                             city="Bay", state="NY", postal_code="00000")
        for _ in range(15):
            self.create()
        filters = dict(address="44 Willow", location="residence", page="2")
        result = self.search(**filters)
        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(result["groups"]["Issue location"], [["10 Elm Street",16]])
        report = self.post("/api/findings/", filters=filters, token=result["token"])
        self.assertEqual(len(report["rows"]), 16)
        self.assertFalse(report["changed"])
        address.address_line_1 = "42 Willow"
        address.save()
        url = f"/api/findings/{report['id']}/"
        self.assertTrue(self.client.get(url).json()["changed"])
        self.post(url, 400, revision=1, notes="", excluded=[], finish=True)

    def test_changed_search_and_unavailable_case(self):
        token = self.search()["token"]
        self.create()
        self.post("/api/findings/", 400, filters={}, token=token)
        r = self.start()
        hidden = self.create()
        assign_owner(hidden, staff=self.other.staffprofile, assigned_by=self.user, reason="Transfer")
        self.post(f"/api/findings/{r['id']}/", 400, revision=1, notes="", excluded=[], number=hidden.case_number)
