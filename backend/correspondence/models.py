from django.db import models
from django.utils import timezone

from cases.models import Agency, Case, CaseActivity, StaffProfile


class Thread(models.Model):
    mailbox = models.ForeignKey(StaffProfile, models.PROTECT)
    agency = models.ForeignKey(Agency, models.PROTECT)
    correspondent = models.EmailField()
    subject = models.CharField(max_length=200)
    case = models.ForeignKey(Case, models.PROTECT, null=True)
    paused = models.BooleanField(default=False)
    revision = models.PositiveIntegerField(default=0)


class Message(models.Model):
    thread = models.ForeignKey(Thread, models.PROTECT, related_name="messages")
    client_id = models.UUIDField(unique=True)
    inbound = models.BooleanField()
    sender = models.EmailField()
    recipient = models.EmailField()
    cc = models.JSONField(default=list)
    body = models.TextField()
    excerpt = models.TextField()
    references = models.JSONField(default=list)
    sent_at = models.DateTimeField(default=timezone.now)
    unread = models.BooleanField(default=False)
    pending = models.BooleanField(default=False)
    activity = models.OneToOneField(CaseActivity, models.PROTECT, null=True)
    responsible = models.ForeignKey(StaffProfile, models.PROTECT, null=True)

    class Meta:
        ordering = ["sent_at", "pk"]


class Association(models.Model):
    thread = models.ForeignKey(Thread, models.PROTECT, related_name="changes")
    actor = models.ForeignKey(StaffProfile, models.PROTECT)
    previous = models.ForeignKey(Case, models.PROTECT, related_name="+", null=True)
    target = models.ForeignKey(Case, models.PROTECT, related_name="+")
    reason = models.TextField()
    changed_at = models.DateTimeField(auto_now_add=True)
    message_ids = models.JSONField()
    excluded_ids = models.JSONField(default=list)
