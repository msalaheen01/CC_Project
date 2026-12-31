from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from . import models as m
from .services import assign_owner, change_status, create_case


class CaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_superuser(username="demo_admin")
        cls.first = m.StaffProfile.objects.create(user=cls.user, display_title="Coordinator")
        cls.second = m.StaffProfile.objects.create(
            user=get_user_model().objects.create_user(username="demo_helper"),
            display_title="Assistant",
        )
        cls.person = m.Constituent.objects.create(
            first_name="Fern", last_name="Example", preferred_language="Spanish",
        )
        cls.category = m.CaseCategory.objects.create(name="Footpaths")
        cls.fields = dict(primary_constituent=cls.person, category=cls.category,
                          title="Loose stone", description="Stone moves underfoot.")
        cls.case = create_case(m.Case(**cls.fields), created_by=cls.user)

    def test_multiple_cases_and_unique_numbers(self):
        other = create_case(m.Case(**self.fields), created_by=self.user)
        self.assertNotEqual(other.case_number, self.case.case_number)
        self.assertEqual(self.person.cases.count(), 2)
        self.assertTrue(timezone.is_aware(other.opened_at))
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.Case.objects.filter(pk=other.pk).update(case_number=self.case.case_number)

    def test_creation_rollback(self):
        with patch.object(m.CaseStatusEvent, "save", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                create_case(m.Case(**self.fields), created_by=self.user)
        self.assertEqual(self.person.cases.count(), 1)

    def test_shared_contacts_and_address_history(self):
        other = m.Constituent.objects.create(first_name="Reed", last_name="Example",
                                             preferred_language="English")
        for person in (self.person, other):
            for value in ("home@example.org", "shared@example.org"):
                person.contacts.create(contact_type="email", value=value)
        with self.assertRaises(ValidationError):
            self.person.contacts.model(constituent=self.person, contact_type="email",
                                       value="invalid").full_clean()
        fields = dict(address_line_1="2 Fiction Way", city="Fable Bay", state="NY",
                      postal_code="00000", valid_from="2025-01-01")
        self.person.addresses.create(**fields, valid_until="2025-12-31")
        self.person.addresses.create(**{**fields, "valid_from": "2026-01-01"})
        self.assertEqual(self.person.addresses.count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.person.addresses.create(**fields, valid_until="2024-01-01")

    def test_agency_history(self):
        links = self.case.agency_links
        a = m.Agency.objects.create(name="Demo Paths", abbreviation="DP")
        b = m.Agency.objects.create(name="Demo Parks", abbreviation="DK")
        link = links.create(agency=a, relationship_type="lead")
        links.create(agency=b, relationship_type="supporting")
        self.assertEqual(self.case.agencies.count(), 2)
        with self.assertRaises(IntegrityError), transaction.atomic():
            links.create(agency=a, relationship_type="supporting")
        link.ended_at = timezone.now()
        link.save()
        links.create(agency=a, relationship_type="referred_to")
        self.assertEqual(links.count(), 3)
        with self.assertRaises(ProtectedError):
            a.delete()

    def test_ownership(self):
        self.assertFalse(self.case.ownerships.exists())
        old = assign_owner(self.case, staff=self.first, assigned_by=self.user, reason="Intake")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.case.ownerships.create(staff=self.second, assigned_by=self.user, reason="Duplicate")
        with self.assertRaises(ValidationError):
            assign_owner(self.case, staff=self.second, assigned_by=self.user, reason=" ")
        self.assertEqual(self.case.ownerships.get(ended_at=None), old)
        new = assign_owner(self.case, staff=self.second, assigned_by=self.user, reason="Coverage")
        old.refresh_from_db()
        self.assertEqual(old.ended_at, new.started_at)
        self.assertEqual(self.case.ownerships.get(ended_at=None).staff, self.second)
        with self.assertRaises(ProtectedError):
            self.first.delete()

    def test_close_and_reopen(self):
        for reason, outcome in [(" ", "resolved"), ("Done", ""), ("Done", "unknown")]:
            with self.assertRaises(ValidationError):
                change_status(self.case, to_status="closed", changed_by=self.user,
                              reason=reason, outcome=outcome)
        closed = change_status(self.case, to_status="closed", changed_by=self.user,
                               reason="Cannot repair", outcome="unresolved")
        self.assertIsNotNone(closed.closed_at)
        with self.assertRaises(ValidationError):
            change_status(closed, to_status="open", changed_by=self.user, reason=" ")
        reopened = change_status(closed, to_status="open", changed_by=self.user, reason="New evidence")
        self.assertIsNone(reopened.closed_at)
        self.assertEqual(list(reopened.status_events.order_by("id").values_list("to_status", "outcome")),
                         [("new", ""), ("closed", "unresolved"), ("open", "")])
        with self.assertRaises(ProtectedError):
            reopened.delete()

    def test_failed_status_update_rolls_back_event(self):
        with patch.object(m.Case, "save", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                change_status(self.case, to_status="open", changed_by=self.user, reason="Review")
        self.assertEqual(self.case.status_events.count(), 1)

    def test_database_checks(self):
        for fields in [dict(status="closed"), dict(priority="urgent"),
                       dict(status="closed", closed_at=self.case.opened_at - timedelta(days=1))]:
            with self.assertRaises(IntegrityError), transaction.atomic():
                m.Case.objects.filter(pk=self.case.pk).update(**fields)
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.case.status_events.create(from_status="new", to_status="closed",
                                           changed_by=self.user, reason="Missing outcome")

    def test_category_cycle(self):
        child = self.category.children.create(name="Stone")
        self.category.parent = child
        with self.assertRaises(ValidationError):
            self.category.full_clean()

    def test_seed_and_admin_inspection(self):
        self.client.force_login(self.user)
        for _ in range(2):
            call_command("seed_cases")
        demo = m.Case.objects.get(case_number="DEMO-001")
        self.assertEqual(demo.activities.count(), 4)
        self.assertEqual(demo.status_events.count(), 4)
        for model in m.Case._meta.app_config.get_models():
            url = reverse(f"admin:cases_{model._meta.model_name}_changelist")
            self.assertEqual(self.client.get(url).status_code, 200)
        event = demo.status_events.get(to_status="closed")
        url = reverse("admin:cases_casestatusevent_change", args=[event.pk])
        self.assertContains(self.client.get(url), "Repair confirmed")
        self.assertEqual(self.client.post(url, {}).status_code, 403)

    def test_admin_create(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("admin:cases_case_add"), {
            "primary_constituent": self.person.pk, "category": self.category.pk,
            "title": "Bridge railing", "description": "Missing bolt", "priority": "high",
        })
        self.assertEqual(response.status_code, 302)
        case = m.Case.objects.get(title="Bridge railing")
        self.assertEqual(case.status_events.get().changed_by, self.user)
        url = reverse("admin:cases_case_change", args=[case.pk])
        self.assertContains(self.client.get(url), case.case_number)
