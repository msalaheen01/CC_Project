from datetime import timedelta
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from cases import models as m, services
from correspondence.followups import classify
from correspondence.models import Message, Outreach, Thread
from correspondence.services import address, log


class Command(BaseCommand):
    help = "Create two fictional follow-up cases for the seed_workflows staff."

    @transaction.atomic
    def handle(self, **options):
        agency = m.Agency.objects.filter(name="Sample Cove Maintenance").first()
        if m.Case.objects.filter(case_number__in=["CHECK-1", "CHECK-2"]).exists():
            self.stdout.write("Follow-up demo already present. Skipped.")
            return
        now = timezone.now()
        for index, (name, title, age, reply) in enumerate([
            ("Laurel", "Pier access ramp", 12, "investigating"),
            ("Linden", "Trail permit", 1, "documents"),
        ], 1):
            person = m.StaffProfile.objects.filter(user__username="flow_"+name.lower(),
                                                   user__last_name="Example", user__first_name=name).first()
            category = m.CaseCategory.objects.filter(name="Example neighborhood repairs").first()
            if not person or not category or not agency:
                raise CommandError("Run seed_workflows first.")
            resident = m.Constituent.objects.create(first_name=["Pine", "Maple"][index-1],
                                                     last_name="Sample", preferred_language="English")
            case = services.create_case(m.Case(
                case_number=f"CHECK-{index}", category=category, primary_constituent=resident,
                title=title, description="Fictional request for "+title,
                opened_at=now-timedelta(days=age+1)), created_by=person.user)
            services.assign_owner(case, staff=person, assigned_by=person.user, reason="Demo intake")
            case.agency_links.create(agency=agency, relationship_type="lead")
            thread = Thread.objects.create(case=case, mailbox=person, agency=agency,
                                            correspondent="site@cove.example.test", subject=title)
            response = "We are still investigating." if index == 1 else "Please provide the permit form."
            for inbound, body in [(False, "Can you check the status?"), (True, response)]:
                local, remote = address(person), thread.correspondent
                letter = Message.objects.create(
                    thread=thread, client_id=uuid4(), inquiry=not inbound, inbound=inbound,
                    sender=remote if inbound else local, recipient=local if inbound else remote,
                    body=body, excerpt=body, sent_at=now-timedelta(days=age, hours=-int(inbound)))
                log(thread, letter)
            classify(Outreach.objects.get(message__thread=thread), person,
                     {"message": letter.pk, "kind": reply})
        self.stdout.write("Created CHECK-1 and CHECK-2.")

