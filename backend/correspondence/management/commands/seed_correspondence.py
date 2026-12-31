from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from cases.models import Agency, StaffProfile
from correspondence.services import deliver


class Command(BaseCommand):
    help = "Add unlinked simulation mail for the flow_linden fixture."

    @transaction.atomic
    def handle(self, **options):
        staff = StaffProfile.objects.filter(user__username="flow_linden", user__first_name="Linden",
                                            user__last_name="Example").first()
        agency = Agency.objects.filter(name="Sample Cove Maintenance").first()
        if not staff or not agency:
            raise CommandError("Run seed_workflows first.")
        if staff.thread_set.filter(messages__client_id=UUID(int=1)).exists():
            self.stdout.write("Already seeded.")
            return
        for i, (subject, body) in enumerate([
            ("Loose railing", "Could you check the loose railing for Oak Sample?"),
            ("Loose railing", "Inspection booked for Oak Sample. Ref: SC-401. 311 #10023"),
            ("Survey map", "Can you clarify the location near the fictional pier?"),
        ], 1):
            key = UUID(int=i)
            thread = deliver(None, staff, thread.pk if i == 2 else None, client_id=key,
                             inbound=i != 1, cc=[], body=body, subject=subject, agency=agency,
                             correspondent="desk@cove.example.test")
        self.stdout.write("Sample conversations available for flow_linden.")
