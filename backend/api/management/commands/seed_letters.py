from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from api.letters import OUTCOMES, change, compose, initial, record
from api.models import Letter
from cases.models import Case, CaseCategory, Constituent, StaffProfile
from cases.services import change_status, create_case

# Issue, category, outcome, shareable facts and case closure.
EXAMPLES = [
    ("the heating repair in your apartment", "Housing", "Constituent confirmed", [
        ("Agency outreach", "We contacted the building manager to arrange a heating inspection."),
        ("Assistance provided", "You confirmed that the repair restored heat to your apartment."),
    ], "resolved"),
    ("the delayed sidewalk inspection", "Streets", "Assistance only", [
        ("Agency outreach", "We requested an inspection from the Willow Bay Streets Office."),
        ("Staff follow-ups", "We followed up twice to request a date for the visit."),
    ], ""),
    ("your request for rental advice", "Housing", "Referral or information", [
        ("Referrals and appointments", "We shared the contact details and intake hours for the Willow Bay Housing Clinic."),
    ], "referred"),
    ("your request for accessible transportation", "Transit", "Agency reported", [
        ("Management coordination", "We asked the service manager to review the route."),
        ("Assistance provided", "The transit office reported that it restored the accessible stop."),
    ], "resolved"),
    ("your application for a library card", "Library", "Assistance only", [
        ("Assistance provided", "We helped you identify the documents needed for your application."),
    ], ""),
]


class Command(BaseCommand):
    help = "Seed five fictional letters once. Use a supervisor account to explore them."

    @transaction.atomic
    def handle(self, **options):
        if Case.objects.filter(case_number__in=[f"TKL-0{i}" for i in range(1, 6)]).exists():
            self.stdout.write("Letter demo identifiers in use. Skipped.")
            return
        user = get_user_model().objects.create_user(username="tkl_fiction", is_active=False,
                                                    first_name="Fern", last_name="Sample")
        StaffProfile.objects.create(user=user, display_title="Caseworker")
        for i, (issue, category, outcome, facts, closure) in enumerate(EXAMPLES, 1):
            person = Constituent.objects.create(first_name=["Ivy", "Ash", "Bay", "Reed", "Sky"][i-1],
                                                last_name="Example", preferred_language="English")
            person.addresses.create(address_line_1=f"{10+i} Storybook Lane", city="Willow Bay",
                                    state="NY", postal_code="00000", is_primary=True,
                                    valid_from=timezone.localdate())
            case = create_case(Case(case_number=f"TKL-0{i}", primary_constituent=person,
                                    category=CaseCategory.objects.get_or_create(name="Fictional "+category)[0],
                                    title=issue.capitalize(), description=issue.capitalize()+"."),
                               created_by=user)
            case = change_status(case, to_status="open", changed_by=user, reason="Fictional intake")
            c = initial(case)
            c.update(issue=issue, outcome=outcome, wording=OUTCOMES[outcome], confirmed=True)
            for module, sentence in facts:
                kind = "Confirmed" if sentence.startswith("You ") else (
                    "Agency claim" if sentence.startswith("The transit") else "Staff action")
                case.activities.create(actor_user=user, activity_type={
                    "Confirmed": "constituent_update", "Agency claim": "agency_update"
                }.get(kind, "staff_action"), direction="outbound" if kind == "Staff action" else "inbound",
                    summary=sentence)
                next(m for m in c["modules"] if m["title"] == module).update(text=sentence, enabled=True)
            if i == 2:
                case.activities.create(actor_user=user, activity_type="staff_action",
                                       direction="outbound", summary="Second scheduling reminder sent.")
            case.activities.create(actor_user=user, activity_type="internal_note", direction="internal",
                                   summary="Confidential scheduling note. Exclude from correspondence.")
            if closure:
                case = change_status(case, to_status="closed", changed_by=user,
                                     reason="Assistance documented", outcome=closure,
                                     outcome_evidence_note=facts[-1][1])
            c["body"] = compose(c)
            letter = Letter(case=case, author=user, content=c)
            record(letter, user, "Create")
            if closure:
                change(letter, user, False, dict(action="Submit" if i == 4 else "Finalize", serial=1))
        self.stdout.write("Created fictional TKL-01 through TKL-05.")
