"""Fictional cases only. Use a separate actor and no credentials."""
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from cases import models as m
from cases.services import assign_owner, change_status, create_case
from api.intelligence import ZONE


# Sequential fixture numbers are referenced by docs/phase-7c/expected.json.
EXAMPLES = [
    ("Heating outage", "No heat in apartment 2. Radiators are cold."),
    ("Heating failure", "Apartment 6 has cold radiators and no heat."),
    ("Heat outage", "Apartment 3 has no heat and freezing radiators."),
    ("Cold radiators", "Heat not working in apartment 9. Rooms are freezing."),
    ("No heating problem", "Heating is working normally. Door buzzer broken."),
    ("Heating failure", "No heat in apartment 4. Radiators are cold."),
    ("Heating outage", "Apartment 5 has cold radiators and no heat."),
    ("Roof damage", "A broken gutter is dripping into the hallway."),
    ("Keys needed", "New tenant needs a mailbox key."),
    ("Missed trash collection", "Garbage bags left behind by collection crew."),
    ("Trash pickup missed", "Garbage bags piling up after missed collection."),
    ("Garbage collection missed", "Trash bags still waiting for pickup."),
    ("Missed garbage pickup", "Trash collection skipped. Full bins remain."),
    ("Trash not collected", "Garbage pickup missed again behind the bins."),
    ("Streetlights out", "Street lighting outage near the east crosswalk."),
    ("Street lighting outage", "Streetlights are dark by the second crossing."),
    ("Streetlights broken", "Dark street lights near the crossing at dusk."),
    ("Benefit application delay", "Waiting for food benefit application approval for weeks."),
    ("Delayed benefits approval", "Food benefit application is pending for a month."),
    ("Benefits processing delay", "Still waiting on food benefit application approval."),
    ("Bench damage", "A park bench is cracked."),
    ("Bench damage", "A second park bench is cracked."),
    ("Fountain leak", "Water leaking at fountain."),
    ("Fountain leak", "Water leaking at fountain."),
    ("Fountain leak", "Water leaking at fountain!"),
    ("Heating outage", "Radiators cold in apartment 1. No heat."),
    ("Heating outage", "Apartment 8 radiators are cold. No heat."),
    ("Mail and parking", "Missing mail and parking permit questions. Also a cold room."),
    ("Translation help", "Request for an interpreter at the front desk."),
    ("Library entrance blocked", "Wheelchair ramp blocked at the reading room."),
    ("Library ramp blocked", "Wheelchair entrance to reading room obstructed."),
    ("Blocked library access", "Wheelchair ramp at library entrance inaccessible."),
]


def populate(actor, other, month):
    previous = (month-timedelta(days=1)).replace(day=1)
    agencies = {name:m.Agency.objects.get_or_create(name="Fictional "+name, defaults={"abbreviation":code})[0]
                for name, code in [("Wren Lighting","FWR"), ("Oriel Benefits","FOB")]}
    categories = {}
    cases = {}
    for i, (title, description) in enumerate(EXAMPLES, 1):
        category, site, agency, development, manager = "Housing", "11 Larkspur Way", None, "", ""
        if i in (6,7):
            site = f"{i} Faraway Drive"
        elif i in (1,2,3,4,5,8,9,26,27,28):
            development, manager = "Larkspur Gardens", "Fictional Wisp Management"
            if i in (2,4,8,27):
                site = "22 Larkspur Way"
        elif i <= 14:
            category, site = "Sanitation", "Kite Court"
        elif i <= 17:
            category, site, agency = "Infrastructure", f"{i} Finch Path", agencies["Wren Lighting"]
        elif i in (18,19,20,29):
            category, site, agency = "Benefits", "", agencies["Oriel Benefits"]
        elif i <= 25:
            category, site = "Parks", "Petal Green" if i<=22 else "Poppy Plaza"
        else:
            category, site = "Other", "Finch Reading Room"
        if category not in categories:
            categories[category] = m.CaseCategory.objects.get_or_create(name="Fictional "+category)[0]
        day = previous if i in (1,2,10) else month
        opened = day.replace(day=7 if i in (23,24,25) else 2+i%14, hour=12)
        person = m.Constituent.objects.create(first_name="Sample", last_name=f"Neighbor {i}",
                                              preferred_language="English", created_by=actor)
        case = create_case(m.Case(case_number=f"COMM-{i:02}", primary_constituent=person,
                           category=categories[category], opened_at=opened, title=title,
                           description=description, issue_location=site, development=development,
                           management=manager, safety_concern=i in (1,4)), created_by=actor)
        cases[i] = case
        if agency:
            case.agency_links.create(agency=agency, relationship_type="lead", added_at=opened)
        if i in (15,16,17):
            dep = case.dependencies.create(party="agency", agency=agency, description="Repair inquiry",
                                           created_at=opened)
            case.activities.create(activity_type="staff_action", direction="outbound", evidence="outreach",
                                   dependency=dep, occurred_at=opened+timedelta(hours=1),
                                   summary="Fictional inquiry sent")
        if i == 26:
            change_status(case, to_status="closed", changed_by=actor, reason="Repair recorded", outcome="resolved")
            case.status_events.filter(to_status="closed").update(changed_at=opened+timedelta(days=1))
            m.Case.objects.filter(pk=case.pk).update(closed_at=opened+timedelta(days=1))
        if i == 27:
            assign_owner(case, staff=other, assigned_by=actor, reason="Separate fictional caseload")
    return cases


class Command(BaseCommand):
    help = "Create a fictional community demonstration for the last completed New York month."

    @transaction.atomic
    def handle(self, **options):
        if m.Case.objects.filter(case_number__startswith="COMM-").exists():
            self.stdout.write("Community demo identifier already present. Skipped.")
            return
        user = get_user_model().objects.create_user("fictional_community_demo", is_active=False)
        other = m.StaffProfile.objects.create(user=user, display_title="Fictional demo")
        today = timezone.localdate(timezone.now(), ZONE)
        previous = today.replace(day=1)-timedelta(days=1)
        populate(user, other, datetime(previous.year, previous.month, 1, tzinfo=ZONE))
        self.stdout.write("Created 32 fictional community cases. Open the previous monthly brief as supervisor.")
