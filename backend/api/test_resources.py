from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import override_settings
from rest_framework.test import APITestCase, APIClient

from cases import models as m
from cases.services import assign_owner, create_case


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ResourceTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        def account(name, group=None):
            user = get_user_model().objects.create_user(name, password="fictional-test-only")
            if group:
                user.groups.add(Group.objects.get(name=group))
            return user

        cls.a = account("demo-a", "liaison")
        cls.b = account("demo-b", "liaison")
        cls.b_staff = m.StaffProfile.objects.create(user=cls.b, display_title="Liaison")
        cls.manager = account("demo-s", "supervisor")
        cls.admin = account("demo-admin", "administrator")
        cls.outsider = account("demo-no-role")
        cls.category = m.CaseCategory.objects.create(name="Demo parks")
        cls.person = m.Constituent.objects.create(first_name="Willow", last_name="Sample",
                                                preferred_language="English")
        cls.fields = dict(title="Missing bench", category=cls.category,
                          primary_constituent=cls.person, description="Seat missing")
        cls.case = create_case(m.Case(**cls.fields), created_by=cls.a)
        cls.url = f"/api/cases/{cls.case.pk}/"
        cls.assignment = {"staff": cls.b_staff.pk, "reason": "Review"}

    def setUp(self):
        self.client.force_login(self.a)

    def post(self, path, data, expected=201):
        response = self.client.post(path, data, format="json")
        self.assertEqual(response.status_code, expected, response.content)
        return response.data

    def test_session_csrf_and_logout(self):
        client = APIClient(enforce_csrf_checks=True)
        url = "/api/session/"
        self.assertEqual(client.get(self.url).status_code, 403)
        login = {"username": self.a.username, "password": "fictional-test-only"}
        self.assertEqual(client.post(url, login).status_code, 403)
        token = client.get(url).data["csrfToken"]
        client.credentials(HTTP_X_CSRFTOKEN=token)
        self.assertEqual(client.post(url, dict(login, password="wrong")).status_code, 403)
        result = client.post(url, login)
        self.assertEqual(result.data["role"], "liaison")
        self.assertEqual(client.get(self.url).status_code, 200)
        self.assertEqual(client.post(self.url + "open/", {"reason": "Review"}).status_code, 403)
        client.credentials(HTTP_X_CSRFTOKEN=result.data["csrfToken"])
        self.assertEqual(client.post(self.url + "open/", {"reason": "Review"}).status_code, 200)
        self.assertEqual(client.delete(url).status_code, 204)
        self.assertEqual(client.get(self.url).status_code, 403)

    def test_proxy_origin(self):
        client = APIClient(enforce_csrf_checks=True)
        url = "/api/session/"
        token = client.get(url).data["csrfToken"]
        for origin, expected in [("https://untrusted.invalid", 403), ("http://127.0.0.1:5173", 204)]:
            result = client.delete(url, HTTP_ORIGIN=origin, HTTP_X_CSRFTOKEN=token)
            self.assertEqual(result.status_code, expected)

    def test_roles(self):
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get("/api/cases/").status_code, 403)
        self.client.force_login(self.manager)
        agency = {"name": "Demo team", "abbreviation": "DT"}
        self.post("/api/agencies/", agency, 403)
        self.client.force_login(self.admin)
        self.post("/api/agencies/", agency)
        self.assertEqual(self.client.get("/api/staff/").data["results"][0].keys(),
                         {"id", "name", "display_title", "timezone", "can_assign"})

    def test_registration_search_and_creation(self):
        person = self.post("/api/constituents/", {"first_name": "Aspen", "last_name": "Example",
                                                 "preferred_language": "English"})
        for kind, value in [("phone", "212-555-0100"), ("email", "tree@example.org")]:
            self.post("/api/contacts/", dict(constituent=person["id"], contact_type=kind, value=value))
        for term in ("Aspen", "tree@", "555-0100"):
            self.assertEqual(self.client.get("/api/constituents/", {"search": term}).data["count"], 1)
        self.post("/api/addresses/", dict(constituent=person["id"], address_line_1="3 Fable Way",
                                          city="Demo", state="NY", postal_code="00000",
                                          valid_from="2026-01-01"))
        case = self.post("/api/cases/", dict(primary_constituent=person["id"], category=self.category.pk,
                                            title="Lamp", description="Flickering"))
        self.assertEqual(case["status"], "new")
        self.assertEqual(m.CaseStatusEvent.objects.get(case_id=case["id"]).changed_by, self.a)
        self.assertEqual(self.client.patch(self.url, {"title": "Bench repair"}).status_code, 200)

    def test_liaison_self_assignment_and_peer_transfer(self):
        staff = m.StaffProfile.objects.create(user=self.a, display_title="Intake")
        manager = m.StaffProfile.objects.create(user=self.manager, display_title="Supervisor")
        choices = {r["id"]: r["can_assign"] for r in self.client.get("/api/staff/").data["results"]}
        self.assertTrue(choices[staff.pk] and choices[self.b_staff.pk])
        self.assertFalse(choices[manager.pk])
        body = dict(primary_constituent=self.person.pk, category=self.category.pk,
                    title="Tree", description="Branch")
        forbidden = dict(self.assignment, staff=manager.pk)
        self.post("/api/cases/", dict(body, assignment=forbidden), 403)
        own = dict(self.assignment, staff=staff.pk)
        for target in (own, self.assignment):
            result = self.post("/api/cases/", dict(body, assignment=target))
            self.assertEqual(result["owner"], target["staff"])
        self.post(self.url + "assign/", own)
        self.post(self.url + "assign/", forbidden, 403)
        self.post(self.url + "assign/", self.assignment)
        self.post(self.url + "assign/", own, 404)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(self.url).data["owner"], self.b_staff.pk)
        self.post(self.url + "assign/", own)

    def test_transfer_revokes_access(self):
        self.post(self.url + "assign/", self.assignment, 403)
        staff = m.StaffProfile.objects.create(user=self.a, display_title="Intake")
        assign_owner(self.case, staff=staff, assigned_by=self.manager, reason="Intake")
        self.client.force_login(self.manager)
        self.post(self.url + "assign/", self.assignment)
        self.assertEqual(self.client.get(f"/api/cases/?staff={staff.pk}").data["count"], 0)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(self.url + "history/?type=ownership").data["count"], 2)
        self.client.force_login(self.a)
        for path in ("cases", "constituents", "ownerships", "status-events"):
            self.assertEqual(self.client.get(f"/api/{path}/").data["count"], 0)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.patch(self.url, {"title": "Denied"}).status_code, 404)
        self.post(self.url + "close/", {"reason": "Denied", "outcome": "withdrawn"}, 404)
        self.post("/api/activities/", self.activity(), 400)
        self.post("/api/contacts/", dict(constituent=self.person.pk, contact_type="phone",
                                         value="212-555-0100"), 400)
        self.post("/api/cases/", dict(primary_constituent=self.person.pk, category=self.category.pk,
                                      title="Denied", description="Denied"), 400)

    def test_shared_person_does_not_grant_access_to_other_cases(self):
        other = create_case(m.Case(**self.fields), created_by=self.b)
        other.activities.create(activity_type="internal_note", direction="internal",
                                summary="Separate intake")
        self.assertEqual(self.client.get("/api/constituents/").data["count"], 1)
        self.assertEqual(self.client.get("/api/cases/").data["count"], 1)
        self.assertEqual(self.client.get("/api/activities/").data["count"], 0)
        self.assertEqual(self.client.get(f"/api/cases/{other.pk}/history/").status_code, 404)
        self.assertEqual(self.client.get("/api/status-events/").data["count"], 1)

    def test_invalid_targets_preserve_owner(self):
        self.client.force_login(self.manager)
        self.post(self.url + "assign/", self.assignment)
        outsider = m.StaffProfile.objects.create(user=self.outsider, display_title="Observer")
        self.post(self.url + "assign/", dict(self.assignment, staff=outsider.pk), 400)
        self.outsider.groups.add(Group.objects.get(name="liaison"))
        self.outsider.is_active = False
        self.outsider.save()
        self.post(self.url + "assign/", dict(self.assignment, staff=outsider.pk), 400)
        self.assertEqual(self.case.ownerships.get().staff, self.b_staff)
        self.assertIsNone(self.case.ownerships.get().ended_at)

    def test_transition_rules(self):
        self.post(self.url + "reopen/", {"reason": "Early"}, 400)
        self.post(self.url + "close/", {"reason": "Missing outcome"}, 400)
        self.post(self.url + "close/", {"reason": "Request withdrawn", "outcome": "withdrawn"}, 200)
        self.post(self.url + "close/", {"reason": "Again", "outcome": "resolved"}, 400)
        self.post(self.url + "reopen/", {"reason": " "}, 400)
        self.post(self.url + "reopen/", {"reason": "Changed circumstances"}, 200)
        events = self.client.get(self.url + "history/").data["results"]
        self.assertEqual([row["to_status"] for row in events], ["open", "closed", "new"])
        self.assertEqual(events[1]["outcome"], "withdrawn")
        self.assertEqual(self.client.delete(f"/api/status-events/{events[0]['id']}/").status_code, 405)

    def activity(self):
        return dict(case=self.case.pk, activity_type="staff_action", direction="outbound",
                    summary="Requested inspection")

    def test_activity_and_spoofing(self):
        row = self.post("/api/activities/", self.activity())
        self.assertEqual(row["actor_user"], self.a.pk)
        self.assertEqual(self.client.patch(f"/api/activities/{row['id']}/", {"summary": "Edit"}).status_code, 405)
        self.post("/api/activities/", dict(self.activity(), actor_user=self.b.pk), 400)
        self.post("/api/activities/", dict(self.activity(), activity_type="status_change"), 400)
        for key in ("created_by", "status", "owner", "primary_constituent", "case_number", "closed_at"):
            self.assertEqual(self.client.patch(self.url, {key: "1"}).status_code, 400)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get(f"/api/activities/{row['id']}/").status_code, 404)

    def test_active_filters(self):
        agency = m.Agency.objects.create(name="Demo park team", abbreviation="DPT")
        link = dict(case=self.case.pk, agency=agency.pk, relationship_type="lead")
        row = self.post("/api/case-agencies/", link)
        self.post("/api/case-agencies/", link, 400)
        self.client.force_login(self.manager)
        self.post(self.url + "assign/", self.assignment)
        params = dict(agency=agency.pk, status="new", priority="medium", staff=self.b_staff.pk,
                      category=self.category.pk)
        for term in ("bench", self.case.case_number):
            self.assertEqual(self.client.get("/api/cases/", dict(params, search=term)).data["count"], 1)
        self.post(f"/api/case-agencies/{row['id']}/end/", {}, 200)
        self.assertEqual(self.client.get("/api/cases/", params).data["count"], 0)
        self.assertEqual(self.client.get("/api/cases/?staff=bad").status_code, 400)

    def test_pagination(self):
        for _ in range(25):
            create_case(m.Case(**self.fields, opened_at=self.case.opened_at), created_by=self.a)
        page = self.client.get("/api/cases/").data
        self.assertEqual(len(page["results"]), 25)
        self.assertEqual(self.client.get(page["next"]).data["results"][0]["id"], self.case.pk)

    def test_intake_permissions_and_rollback(self):
        agency = m.Agency.objects.create(name="Example Parks", abbreviation="EP")
        link = {"agency": agency.pk, "relationship_type": "lead"}
        body = dict(primary_constituent=self.person.pk, category=self.category.pk,
                    title="A tree", description="Fallen branch", assignment=self.assignment)
        self.post("/api/cases/", body, 403)
        self.client.force_login(self.manager)
        self.post("/api/cases/", dict(body, links=[link, link]), 400)
        self.assertEqual(m.Case.objects.count(), 1)
        result = self.post("/api/cases/", dict(body, links=[link]))
        self.assertEqual(result["owner"], self.b_staff.pk)
        self.assertEqual(result["agencies"], [agency.pk])
        self.assertEqual(self.client.patch(self.url, {"assignment": self.assignment}, format="json").status_code, 400)
        self.assertEqual(self.client.get("/api/cases/?ordering=title").data["results"][0]["id"], result["id"])
        self.assertEqual(self.client.get("/api/cases/?ordering=invalid").status_code, 400)
        self.assertEqual(self.client.get("/api/cases/?constituent=99999").data["count"], 0)
        self.client.force_login(self.b)
        self.assertEqual(self.client.get("/api/session/").data["staff"], self.b_staff.pk)
