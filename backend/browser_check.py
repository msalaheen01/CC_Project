"""Explicit browser suite. Run with manage.py test browser_check --settings=config.browser_settings."""
import os
import secrets
import subprocess
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.test import LiveServerTestCase, override_settings
from django.utils import timezone

from cases.models import Case, StaffProfile
from cases.services import create_case, assign_owner


@override_settings(CSRF_TRUSTED_ORIGINS=["http://127.0.0.1:5193"])
class BrowserCheck(LiveServerTestCase):
    host = "127.0.0.1"

    def test_office_workflows(self):
        call_command("seed_cases")
        if os.environ.get("COMMUNITY_DEMO"):
            call_command("seed_community")
        sample = Case.objects.get(case_number="DEMO-002")
        for index in range(24):
            create_case(Case(
                title=f"Sample path {index}", description="Fictional path inspection",
                primary_constituent=sample.primary_constituent, category=sample.category,
            ), created_by=sample.created_by)
        password = secrets.token_urlsafe(24)
        for username, role in (("Robin", "liaison"), ("Sage", "supervisor"), ("Quinn", "liaison"),
                               ("Rowan", "administrator")):
            user = get_user_model().objects.create_user(username, password=password, first_name=username)
            user.groups.add(Group.objects.get(name=role))
            profile = StaffProfile.objects.create(user=user, display_title=role)
            if username == "Robin":
                for days, minutes in ((8, 0), (9, 120)):
                    start = (timezone.now() + timedelta(days=days)).replace(hour=14, minute=0)
                    profile.shifts.create(starts_at=start, ends_at=start+timedelta(hours=2),
                                          available_minutes=minutes)
            if role == "administrator":
                assign_owner(sample, staff=profile, assigned_by=user, reason="Coverage")
                now = timezone.now()
                sample.tasks.create(staff=profile, title="Example inspection", task_type="other",
                                    due_at=now-timedelta(hours=2), commitment=True,
                                    actionable_at=now-timedelta(days=1), estimated_minutes=15,
                                    hard_deadline=now+timedelta(days=1))
        subprocess.run(
            ["node", "browser-check.mjs"], cwd=settings.BASE_DIR.parent / "frontend",
            check=True, timeout=150,
            env={**os.environ, "TEST_ORIGIN": self.live_server_url, "TEST_PASSWORD": password},
        )
