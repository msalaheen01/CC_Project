from itertools import groupby

from django.core.management.base import BaseCommand, CommandError

from cases.models import WorkShift
from cases.shifts import partition


class Command(BaseCommand):
    help = "Read-only validation of work shift duration, capacity and overlap."

    def handle(self, **options):
        shifts = WorkShift.objects.order_by("staff_id", "starts_at", "pk").iterator()
        bad = []
        for _, group in groupby(shifts, key=lambda shift: shift.staff_id):
            bad.extend(s.pk for s in partition(group)[1])
        if bad:
            raise CommandError("Invalid or conflicting shift IDs: " + ", ".join(map(str, bad)))
        self.stdout.write("No invalid shifts.")

