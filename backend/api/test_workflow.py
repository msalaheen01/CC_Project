from datetime import timedelta
from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from cases import models as m
from cases.services import create_case, assign_owner, change_status


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class WorkflowTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        def profile(name, role):
            user = get_user_model().objects.create_user(name, first_name=name)
            user.groups.add(Group.objects.get(name=role))
            return m.StaffProfile.objects.create(user=user, display_title="Caseworker")

        cls.admin = profile("River", "administrator")
        cls.manager = profile("Hill", "supervisor")
        cls.owner = profile("Glen", "liaison")
        cls.other = profile("Vale", "liaison")
        cls.now = timezone.now()
        fields = dict(title="Lamp", description="Broken glass",
                      primary_constituent=m.Constituent.objects.create(
                          first_name="Pine", last_name="Example", preferred_language="English"),
                      category=m.CaseCategory.objects.create(name="Lighting"))
        cls.case = create_case(m.Case(**fields), created_by=cls.owner.user)
        cls.second = create_case(m.Case(**fields), created_by=cls.other.user)
        assign_owner(cls.case, staff=cls.owner, assigned_by=cls.manager.user, reason="Coverage")
        cls.body = dict(case=cls.case.pk, staff=cls.owner.pk, title="Check status",
                        task_type="case_review", actionable_at=cls.now-timedelta(days=2),
                        due_at=cls.now-timedelta(days=1), hard_deadline=cls.now+timedelta(days=3),
                        estimated_minutes=20)

    def setUp(self):
        self.client.force_login(self.owner.user)

    def send(self, path, data=None, status=201, method="post"):
        response = getattr(self.client, method)("/api/"+path+"/", data or {}, format="json")
        self.assertEqual(response.status_code, status, response.content)
        return response.data

    def test_task_actions_and_closure(self):
        task = self.send("tasks", self.body)
        self.assertTrue(task["overdue"])
        path = f"tasks/{task['id']}/"
        close = dict(reason="Repaired", outcome="resolved")
        self.send(f"cases/{self.case.pk}/close", close, 400)
        with self.assertRaises(ValidationError):
            change_status(self.case, to_status="closed", changed_by=self.owner.user, **close)
        self.send(path+"start", status=200)
        self.send(path+"start", status=400)
        self.send(path+"defer", dict(revised_due=self.now, reason=" "), 400)
        for n in (1, 2):
            row = self.send(path+"defer", dict(revised_due=self.now+timedelta(days=n),
                                               reason="Waiting"), 200)
            self.assertEqual(len(row["deferrals"]), n)
            self.assertEqual(row["hard_deadline"], task["hard_deadline"])
        self.send(path+"defer", dict(revised_due=self.now+timedelta(days=4), reason="Late"), 400)
        self.assertFalse(self.case.reviews.exists())
        row = self.send(path+"complete", status=200)
        self.assertEqual(row["completed_by"], self.owner.pk)
        self.assertFalse(row["overdue"])
        self.send(path+"cancel", {"reason": "Undo"}, 400)
        self.send(f"cases/{self.case.pk}/close", close, 200)
        self.send("tasks", self.body, 400)

    def test_filters_and_validation(self):
        self.send("tasks", dict(self.body, estimated_minutes=0), 400)
        self.send("tasks", dict(self.body, actionable_at=self.now), 400)
        self.send("tasks", dict(self.body, status="completed"), 400)
        task = self.send("tasks", self.body)
        params = dict(case=self.case.pk, staff=self.owner.pk, search="status", status="pending",
                      task_type="case_review", due=self.body["due_at"].date(), overdue="true")
        self.assertEqual(self.client.get("/api/tasks/", params).data["count"], 1)
        self.assertEqual(self.client.get("/api/tasks/?due=invalid").status_code, 400)
        path = f"tasks/{task['id']}"
        self.send(path, {"status": "cancelled"}, 405, "patch")
        self.send(path+"/cancel", {"reason": ""}, 400)
        self.send(path+"/cancel", {"reason": "Duplicate"}, 200)
        self.assertEqual(self.client.get("/api/tasks/", params).data["count"], 0)

    def test_dependencies_and_reviews(self):
        agency = m.Agency.objects.create(name="Demo lamps", abbreviation="DL")
        body = dict(case=self.case.pk, party="agency", description="Waiting for crew", agency=agency.pk)
        self.send("dependencies", body, 400)
        self.case.agency_links.create(agency=agency, relationship_type="lead")
        dep = self.send("dependencies", body)
        self.send("tasks", dict(self.body, dependency=dep["id"]))
        self.send("activities", dict(case=self.case.pk, summary="Mail", direction="inbound",
                                     activity_type="received_correspondence"))
        self.assertFalse(self.case.reviews.exists())
        self.send("reviews", dict(case=self.case.pk, assessment=" ", next_action="Call"), 400)
        row = self.send("reviews", dict(case=self.case.pk, assessment="Crew delayed", next_action="Call"))
        self.assertEqual(row["reviewer"], self.owner.pk)
        path = f"dependencies/{dep['id']}/resolve"
        self.send(path, {"resolution_notes": "Answered"}, 200)
        self.send(path, {"resolution_notes": "Again"}, 400)
        self.send("tasks", dict(self.body, dependency=dep["id"]), 400)
        self.assertEqual(self.case.tasks.get().status, "pending")
        self.client.force_login(self.manager.user)
        other = self.send("dependencies", dict(case=self.second.pk, party="staff", description="Review"))
        self.send("tasks", dict(self.body, dependency=other["id"]), 400)

    def test_flag_history(self):
        body = dict(case=self.case.pk, flag_type="cm_monitoring", reason="Office request")
        flag = self.send("flags", body)
        self.send("flags", body, 400)
        with self.assertRaises(IntegrityError), transaction.atomic():
            m.CaseFlag.objects.create(case=self.case, flag_type="cm_monitoring",
                                      reason="Duplicate", applied_by=self.owner)
        self.send(f"flags/{flag['id']}/remove", {"reason": "Ended"}, 200)
        self.send("flags", body)
        self.assertEqual(self.case.flags.count(), 2)
        self.case.refresh_from_db()
        self.assertEqual(self.case.priority, "medium")

    def test_scope_and_transfer(self):
        self.send("tasks", dict(self.body, staff=self.manager.pk), 403)
        task = self.send("tasks", self.body)
        path = f"tasks/{task['id']}/"
        self.send(path+"reassign", {"staff": self.manager.pk}, 403)
        self.client.force_login(self.other.user)
        self.send(path+"complete", status=404)
        self.assertEqual(self.client.get("/api/tasks/").data["count"], 0)
        self.send("reviews", dict(case=self.case.pk, assessment="No", next_action="No"), 400)
        self.client.force_login(self.manager.user)
        self.send(path+"reassign", {"staff": self.other.pk}, 400)
        self.send(path+"reassign", {"staff": self.manager.pk}, 200)
        self.client.force_login(self.owner.user)
        self.send(path+"complete", status=403)

    def test_staff_permissions_and_preservation(self):
        self.send("tasks", self.body)
        self.assertEqual(self.client.get("/api/team/").status_code, 403)
        self.client.force_login(self.manager.user)
        path = f"team/{self.owner.pk}"
        self.send(path, {"is_active": False}, 403, "patch")
        self.client.force_login(self.admin.user)
        body = dict(username="demo_brook", first_name="Brook", last_name="Example",
                    display_title="Advisor", role="supervisor", password=token_urlsafe(24))
        created = self.send("team", body)
        self.assertNotIn("password", created)
        self.assertTrue(get_user_model().objects.get(username="demo_brook").check_password(body["password"]))
        self.send("team", body, 400)
        self.send(f"team/{self.admin.pk}", {"role": "liaison"}, 403, "patch")
        self.send(f"team/{created['id']}", {"role": "administrator"}, 200, "patch")
        row = self.send(path, {"is_active": False}, 200, "patch")
        self.assertEqual((row["assigned_cases"], row["outstanding_tasks"]), (1, 1))
        self.assertEqual(self.case.ownerships.get().staff_id, self.owner.pk)
        self.send("tasks", self.body, 400)
        self.send(path, {"is_active": True}, 200, "patch")

    def test_shifts(self):
        body = dict(staff=self.owner.pk, starts_at=self.now, ends_at=self.now+timedelta(hours=4),
                    available_minutes=190)
        self.send("shifts", body, 403)
        self.client.force_login(self.admin.user)
        self.send("shifts", dict(body, available_minutes=241), 400)
        self.send("shifts", dict(body, ends_at=self.now), 400)
        row = self.send("shifts", body)
        self.send("shifts", body, 400)
        self.send("shifts", dict(body, starts_at=body["ends_at"], ends_at=self.now+timedelta(hours=8)))
        self.send(f"shifts/{row['id']}", {"available_minutes": 0}, 200, "patch")
        self.send(f"shifts/{row['id']}", {"ends_at": self.now+timedelta(hours=5)}, 400, "patch")

