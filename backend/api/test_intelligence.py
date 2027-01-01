from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework.test import APITestCase

from cases import models as m
from cases.services import create_case, assign_owner, change_status
from care.models import SchedulingPolicy
from .intelligence import lexical, terms


class IntelligenceTests(APITestCase):
    url = "/api/intelligence/"

    def setUp(self):
        self.now = datetime(2025, 1, 12, 16, tzinfo=timezone.utc)
        self.enterContext(patch("django.utils.timezone.now", return_value=self.now))
        self.user, self.other = [get_user_model().objects.create_user(n) for n in ("test_intel", "test_other")]
        for user in (self.user, self.other):
            user.groups.add(Group.objects.get_or_create(name="liaison")[0])
            m.StaffProfile.objects.create(user=user, display_title="Fictional liaison")
        self.client.force_authenticate(self.user)
        self.category = m.CaseCategory.objects.create(name="Fictional housing")
        self.person = m.Constituent.objects.create(first_name="Mira", last_name="Example",
                                                   preferred_language="English")
        self.case = self.create()

    def create(self, **fields):
        values = dict(title="Kitchen repair", description="Cold rooms and a broken oven.",
                      category=self.category, primary_constituent=self.person,
                      opened_at=self.now-timedelta(days=10), issue_location="10 Elm Street")
        return create_case(m.Case(**{**values, **fields}), created_by=self.user)

    def search(self, **data):
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("no-store", response["Cache-Control"])
        return response.json()

    def test_structured_filters_and_lexical(self):
        other = self.create(title="Heating", issue_location="110 Elm Street")
        assign_owner(self.case, staff=self.user.staffprofile, assigned_by=self.user, reason="Test")
        result = self.search(query="kichen, repairs", name="mira example", number=self.case.case_number.lower(),
                             staff=self.user.staffprofile.pk, category=self.category.pk,
                             address="10 Elm St.", status="new", start="2025-01-02", end="2025-01-02")
        self.assertEqual(result["rows"][0]["id"], self.case.pk)
        self.assertTrue(any("kitchen" in s for s in result["rows"][0]["reasons"]))
        self.assertEqual(self.search(address="10 Elm St")["counts"]["total"], 1)
        self.assertEqual(self.search(staff=0)["rows"][0]["id"], other.pk)
        self.assertEqual(self.search(start="2025-01-03")["counts"]["total"], 0)
        self.assertEqual(self.search(query="ovens")["counts"]["total"], 2)
        self.assertTrue(lexical(terms("street lights"), "Streetlights", "")[0])
        self.assertTrue(lexical(terms("streetlights"), "Street-lights", "")[0])
        self.assertGreater(lexical(terms("cold rooms"), "Cold rooms", "none")[0],
                           lexical(terms("cold rooms"), "Cold", "none")[0])
        self.person.addresses.create(address_line_1="7 Hill Road", valid_from=self.now.date(),
                                     city="Bay", state="NY", postal_code="00000")
        self.assertEqual(self.search(address="7 Hill Rd")["counts"]["total"], 2)
        self.assertEqual(self.search(query="Hill")["counts"]["total"], 0)

    def test_denied_records_have_no_effect(self):
        original = self.search(query="kitchen")
        hidden = self.create(category=m.CaseCategory.objects.create(name="Hidden category"))
        assign_owner(hidden, staff=self.other.staffprofile, assigned_by=self.other, reason="Private")
        self.assertEqual(original, self.search(query="kitchen"))
        self.assertEqual(self.search(number=hidden.case_number)["counts"]["total"], 0)
        assign_owner(self.case, staff=self.other.staffprofile, assigned_by=self.other, reason="Transfer")
        self.assertFalse(any(self.search()["counts"].values()))
        self.client.force_authenticate(self.other)
        self.assertEqual(self.search()["counts"]["total"], 2)
        self.other.groups.clear()
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(self.url, {}, format="json").status_code, 403)

    def test_live_edits_and_excluded_notes(self):
        self.case.activities.create(activity_type="internal_note", direction="internal", summary="Lagoon")
        self.case.letters.create(author=self.user, content={"body": "Lagoon"})
        self.assertEqual(self.search(query="lagoon")["counts"]["total"], 0)
        self.case.description = "Lagoon"
        self.case.title = "Dock"
        self.case.save()
        self.assertEqual(self.search(query="lagoon")["counts"]["total"], 1)
        self.assertEqual(self.search(query="kitchen")["counts"]["total"], 0)
        self.assertEqual(self.client.post(self.url, {"start":"2025-01-04","end":"2025-01-01"},
                                          format="json").status_code, 400)
        self.assertEqual(self.client.post(self.url, {"notes":"secret"},format="json").status_code, 400)

    def test_full_set_counts_and_thresholds(self):
        policy = SchedulingPolicy.objects.last()
        self.case.opened_at = self.now-timedelta(days=policy.medium_days)
        self.case.save()
        agency = m.Agency.objects.create(name="Fictional repairs", abbreviation="FR")
        for i in range(2):
            self.case.dependencies.create(party="agency", agency=agency, description="Lagoon",
                                           created_at=self.now-timedelta(days=policy.followup_days+1))
        for i in range(16):
            obj = self.create()
            change_status(obj, to_status="closed", changed_by=self.user, reason="Sample",
                          outcome="resolved" if i < 4 else "unresolved")
        first = self.search(query="kitchen")
        second = self.search(query="kitchen", page=2)
        self.assertEqual(len(first["rows"]), 15)
        self.assertEqual(len(second["rows"]), 2)
        self.assertEqual(first["counts"], second["counts"])
        self.assertEqual(first["counts"], dict(total=17, unresolved=13, closed=16,
                                               resolved=4, agency=1, review=1))
        self.case.reviews.create(reviewed_at=self.now, reviewer=self.user.staffprofile, assessment="Review", next_action="Wait")
        self.assertEqual(self.search()["counts"]["review"], 0)
        self.assertFalse(self.search(query="Lagoon")["rows"])
