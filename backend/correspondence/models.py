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
    inquiry = models.BooleanField(default=False)
    following = models.ForeignKey("Outreach", models.PROTECT, null=True, related_name="attempts")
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


class Outreach(models.Model):
    """One dated response window per logged inquiry, on an existing case dependency."""
    message = models.OneToOneField(Message, models.PROTECT)
    dependency = models.ForeignKey("cases.CaseDependency", models.PROTECT, related_name="windows")
    due = models.DateField()
    ended_at = models.DateTimeField(null=True)
    outcome = models.CharField(max_length=16, blank=True)
    ended_by = models.ForeignKey(StaffProfile, models.PROTECT, null=True)
    reason = models.TextField(blank=True)
    evidence = models.ForeignKey(Message, models.PROTECT, null=True, related_name="satisfied")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["dependency"], condition=models.Q(ended_at=None),
                                                name="one_open_response_window")]


class ResponseReview(models.Model):
    window = models.ForeignKey(Outreach, models.PROTECT, related_name="reviews")
    message = models.ForeignKey(Message, models.PROTECT, related_name="reviews")
    kind = models.CharField(max_length=20)
    reviewer = models.ForeignKey(StaffProfile, models.PROTECT)
    reviewed_at = models.DateTimeField(default=timezone.now)
    decision = models.CharField(max_length=16, blank=True)
    decided_by = models.ForeignKey(StaffProfile, models.PROTECT, related_name="+", null=True)
    decided_at = models.DateTimeField(null=True)
    action = models.CharField(max_length=200, blank=True)
    planned = models.DateField(null=True)
    task = models.ForeignKey("cases.CaseTask", models.PROTECT, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["message"], condition=~models.Q(kind="uncertain"),
                                                name="one_final_mail_review")]
