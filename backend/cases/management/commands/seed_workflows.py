from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from cases import models as m
from cases import services, workflow


class Command(BaseCommand):
    help = "Add a standalone fictional workflow batch once. Staff have unusable passwords."

    @transaction.atomic
    def handle(self, **options):
        if m.Case.objects.filter(case_number__in=[f"FLOW-{i}" for i in range(1, 5)]).exists():
            self.stdout.write("Workflow sample already present. Skipped.")
            return
        now = timezone.now()
        day = timedelta(days=1)
        staff = []
        for name, hours in (("Linden", 8), ("Laurel", 4)):
            user = get_user_model().objects.create_user(
                f"flow_{name.lower()}", first_name=name, last_name="Example")
            user.groups.add(Group.objects.get(name="liaison"))
            person = m.StaffProfile.objects.create(user=user, display_title="Liaison")
            staff.append(person)
            for n in range(1, 8):
                start = (now + day*n).replace(hour=14, minute=0, second=0, microsecond=0)
                if start.weekday() < 5 and (hours == 8 or start.weekday() != 2):
                    workflow.save_shift(staff=person, starts_at=start,
                                        ends_at=start+timedelta(hours=hours),
                                        available_minutes=hours*45 if n != 3 else hours*30)
        category = m.CaseCategory.objects.create(name="Example neighborhood repairs")
        agency = m.Agency.objects.create(name="Sample Cove Maintenance", abbreviation="SCM")
        for i, title in enumerate(("Loose railing", "Missing sign", "Broken gate", "Cracked paving"), 1):
            owner = staff[i == 4]
            opened = now - day*(110 - 12*i)
            resident = m.Constituent.objects.create(first_name=("Oak", "Elm", "Fir", "Ash")[i-1],
                                                     last_name="Sample", preferred_language="English")
            case = services.create_case(m.Case(
                primary_constituent=resident, category=category, opened_at=opened, title=title,
                case_number=f"FLOW-{i}", description=f"{title} beside Sample Cove footpath.",
            ), created_by=owner.user)
            services.assign_owner(case, staff=owner, assigned_by=owner.user, reason="Sample intake")
            case = services.change_status(case, to_status="open", changed_by=owner.user, reason="Checking site")
            case.agency_links.create(agency=agency, relationship_type="lead")
            dep = workflow.add_record(
                m.CaseDependency, case=case, party="agency" if i < 3 else "constituent",
                agency=agency if i < 3 else None,
                description="Awaiting inspection report" if i < 3 else "Awaiting location confirmation")
            task = workflow.add_record(
                m.CaseTask, case=case, dependency=dep, staff=owner, estimated_minutes=25,
                title="Confirm inspection" if i < 3 else "Request site details",
                task_type="agency_follow_up" if i < 3 else "constituent_update",
                instructions="Record the response in the case timeline.",
                created_at=now-8*day, actionable_at=now-7*day,
                due_at=now+day*(i-3), hard_deadline=now+day*3)
            if i == 1:
                for n, reason in [(1, "Crew unavailable"), (2, "Second visit requested")]:
                    workflow.change_task(task, "defer", actor=owner.user, revised_due=now+day*n,
                                         reason=reason)
                workflow.add_record(m.CaseFlag, case=case, flag_type="cm_monitoring",
                                    applied_by=owner, reason="Requested progress reports")
            if i == 4:
                workflow.add_record(m.CaseReview, case=case, reviewer=owner,
                                    assessment="Site details missing", next_action="Call resident")
        self.stdout.write("Created FLOW-1 through FLOW-4.")
