from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from cases import models as m
from cases.services import assign_owner, change_status, create_case


class Command(BaseCommand):
    help = "Load a fictional case history once, without resetting existing records."

    @transaction.atomic
    def handle(self, **options):
        if m.Case.objects.filter(case_number__in=["DEMO-001", "DEMO-002"]).exists():
            self.stdout.write("Demo identifier already present. Skipping seed.")
            return

        staff = []
        for name in ("Aster", "Finch"):
            user = get_user_model().objects.create_user(
                username=f"demo_{name.lower()}", first_name=name, last_name="Sample",
                is_active=False,
            )
            staff.append(m.StaffProfile.objects.create(user=user, display_title="Caseworker"))
        actor = staff[0].user
        resident = m.Constituent.objects.create(
            first_name="Mira", last_name="Example", preferred_language="English",
        )
        resident.contacts.create(contact_type="email", value="mira@example.org", is_primary=True)
        resident.contacts.create(contact_type="phone", value="212-555-0142")
        resident.addresses.create(address_line_1="8 Paper Lane", city="Fable Bay",
                                  state="NY", postal_code="00000", valid_from="2025-04-01",
                                  is_primary=True)
        parent = m.CaseCategory.objects.create(name="Demo public spaces")
        category = parent.children.create(name="Demo path lighting")
        case = create_case(m.Case(
            case_number="DEMO-001", primary_constituent=resident, category=category,
            title="Dark walkway", description="Two path lamps flicker after sunset.",
            issue_location="Paper Lane footbridge",
        ), created_by=actor)
        create_case(m.Case(
            case_number="DEMO-002", primary_constituent=resident, category=category,
            title="Broken lamp cover", description="Cracked cover beside the library.",
        ), created_by=actor)
        for name, abbr, role in [
            ("Fable Bay Lighting Office", "FBLO", "lead"),
            ("Fable Bay Paths Bureau", "FBPB", "supporting"),
        ]:
            agency = m.Agency.objects.create(name=name, abbreviation=abbr)
            case.agency_links.create(agency=agency, relationship_type=role)
        for owner, reason in zip(staff, ("Intake", "Transferred to lighting specialist")):
            assign_owner(case, staff=owner, assigned_by=actor, reason=reason)
        change_status(case, to_status="open", changed_by=actor, reason="Inspection requested")
        for kind, direction, result, summary in [
            ("staff_action", "outbound", "", "Sent lamp numbers to lighting office"),
            ("agency_update", "inbound", "", "Crew reported both lamps repaired"),
            ("attempted_contact", "outbound", "not_reached", "No answer by phone"),
            ("constituent_update", "inbound", "reached", "Resident confirmed working lights"),
        ]:
            case.activities.create(activity_type=kind, direction=direction, contact_result=result,
                                   summary=summary, actor_user=actor if direction == "outbound" else None)
        change_status(case, to_status="closed", changed_by=actor, reason="Repair confirmed",
                      outcome="resolved", outcome_evidence_note="Resident called after sunset.")
        change_status(case, to_status="open", changed_by=actor, reason="Flickering returned")
        self.stdout.write("Created DEMO-001 and DEMO-002.")
