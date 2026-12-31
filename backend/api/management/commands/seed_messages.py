from datetime import timedelta
from types import SimpleNamespace

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from api.messaging import send, convert
from api.models import Channel
from cases import models as m
from cases.services import create_case, assign_owner


class Command(BaseCommand):
    help = "Add fictional office conversations and a temporary coverage exercise."

    @transaction.atomic
    def handle(self, **options):
        if m.Case.objects.filter(case_number="TEAM-1").exists():
            self.stdout.write("Messaging demo already present. Skipped.")
            return
        try:
            linden, laurel = [m.StaffProfile.objects.get(user__username="flow_"+name.lower(),
                                                        user__first_name=name, user__last_name="Example")
                              for name in ("Linden", "Laurel")]
            category = m.CaseCategory.objects.get(name="Example neighborhood repairs")
        except (m.StaffProfile.DoesNotExist, m.CaseCategory.DoesNotExist):
            raise CommandError("Run seed_workflows first.")
        if not Channel.objects.exists():
            raise CommandError("Apply migrations first.")
        case = create_case(m.Case(
            case_number="TEAM-1", category=category, priority="high", title="Walkway lighting",
            description="A fictional pedestrian ramp has no lighting.",
            primary_constituent=m.Constituent.objects.create(
                first_name="Hazel", last_name="Sample", preferred_language="English")),
            created_by=linden.user)
        assign_owner(case, staff=linden, assigned_by=linden.user, reason="Fictional intake")
        office = SimpleNamespace(user=linden.user, role="liaison")
        part_time = SimpleNamespace(user=laurel.user, role="liaison")

        def room(name):
            return (Channel.objects.filter(name=name).first() or Channel.objects.first()).pk

        root = send(office, linden, dict(channel=room("General"), mentions=[laurel.pk],
                                         body="Please check the morning intake rota."))
        send(part_time, laurel, dict(parent=root.pk, mentions=[], body="I can cover the first two hours."))
        send(part_time, laurel, dict(channel=room("Scheduling"), mentions=[],
                                     body="The next desk shift starts after the team briefing."))
        send(office, linden, dict(recipient=laurel.pk, mentions=[laurel.pk],
                                  body="Can you cover the repair desk while I am out?"))
        deadline = timezone.now()+timedelta(days=3)
        note = send(office, linden, dict(channel=room("Constituent Services"), case=case.pk,
                                        body="Please cover this walkway lighting request.", mentions=[laurel.pk]))
        convert(office, linden, note, dict(
            confirm=True, kind="cover", staff=laurel.pk, instruction="Review the unlit ramp report.",
            deadline=deadline, obligations="Check inspection availability.",
            correspondence="No agency reply logged yet.", deadlines="Check the ramp before handback."))
        referral = send(part_time, laurel, dict(channel=room("Legislative"), case=case.pk, mentions=[],
                                               body="Council Member request: confirm inspection timing."))
        convert(part_time, laurel, referral, dict(confirm=True, kind="cm_referral", staff=laurel.pk,
                                                  instruction="Confirm inspection timing.", deadline=deadline))
        self.stdout.write("Created TEAM-1, fictional office messages, a handoff and a referral.")

