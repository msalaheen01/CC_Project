from django.db import models
from django.utils import timezone

from cases.models import Case, CaseFlag, CaseOwnership, CaseTask, StaffProfile


class Channel(models.Model):
    name = models.CharField(max_length=70, unique=True)

    class Meta:
        ordering = ["pk"]


class Post(models.Model):
    author = models.ForeignKey(StaffProfile, models.PROTECT, related_name="posts")
    channel = models.ForeignKey(Channel, models.PROTECT, null=True)
    recipient = models.ForeignKey(StaffProfile, models.PROTECT, related_name="direct_posts", null=True)
    parent = models.ForeignKey("self", models.PROTECT, null=True, related_name="replies")
    case = models.ForeignKey(Case, models.PROTECT, null=True)
    linked_by = models.ForeignKey(StaffProfile, models.PROTECT, null=True, related_name="+")
    linked_at = models.DateTimeField(null=True)
    body = models.TextField()
    sent_at = models.DateTimeField(default=timezone.now)
    mentions = models.ManyToManyField(StaffProfile, related_name="mentions")
    readers = models.ManyToManyField(StaffProfile, related_name="read_posts")

    class Meta:
        ordering = ["sent_at", "pk"]
        constraints = [models.CheckConstraint(
            condition=models.Q(channel=None, recipient__isnull=False)
            | models.Q(channel__isnull=False, recipient=None), name="post_one_destination")]


class Conversion(models.Model):
    post = models.ForeignKey(Post, models.PROTECT, related_name="actions")
    kind = models.CharField(max_length=20)
    actor = models.ForeignKey(StaffProfile, models.PROTECT, related_name="+")
    staff = models.ForeignKey(StaffProfile, models.PROTECT, related_name="+")
    created_at = models.DateTimeField(default=timezone.now)
    instruction = models.TextField()
    deadline = models.DateTimeField(null=True)
    ownership = models.OneToOneField(CaseOwnership, models.PROTECT, null=True)
    task = models.OneToOneField(CaseTask, models.PROTECT, null=True)
    flag = models.OneToOneField(CaseFlag, models.PROTECT, null=True)
    previous = models.ForeignKey(StaffProfile, models.PROTECT, null=True, related_name="+")
    obligations = models.TextField(blank=True)
    correspondence = models.TextField(blank=True)
    deadlines = models.TextField(blank=True)
    handback = models.OneToOneField(CaseOwnership, models.PROTECT, null=True, related_name="returned_cover")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["post", "kind"], name="single_message_action")]


class Letter(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="letters")
    author = models.ForeignKey("auth.User", models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    modified = models.DateTimeField(auto_now=True)
    first_final = models.DateTimeField(null=True)
    state = models.CharField(max_length=24, default="Draft")
    review = models.CharField(max_length=24, default="Optional")
    version = models.PositiveIntegerField(default=1)
    serial = models.PositiveIntegerField(default=0)
    content = models.JSONField()


class LetterEvent(models.Model):
    letter = models.ForeignKey(Letter, models.PROTECT, related_name="events")
    actor = models.ForeignKey("auth.User", models.PROTECT)
    at = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=32)
    comment = models.TextField(blank=True)
    version = models.PositiveIntegerField()
    snapshot = models.JSONField()


class Finding(models.Model):
    creator = models.ForeignKey("auth.User", models.PROTECT, related_name="+")
    reviewer = models.ForeignKey("auth.User", models.PROTECT, related_name="+")
    created = models.DateTimeField(default=timezone.now)
    reviewed = models.DateTimeField(null=True)
    question = models.TextField(blank=True)
    filters = models.JSONField()
    method = models.CharField(max_length=32)
    candidates = models.JSONField()
    added = models.JSONField(default=list)
    excluded = models.JSONField(default=list)
    notes = models.TextField(blank=True)
    revision = models.PositiveIntegerField(default=1)
    snapshot = models.JSONField(default=dict)
    fingerprint = models.CharField(max_length=64)


class CommunityMark(models.Model):
    # Personal decisions apply only to the exact authorized group fingerprint.
    user = models.ForeignKey("auth.User", models.CASCADE)
    signature = models.CharField(max_length=64)
    state = models.CharField(max_length=16, default="new")
    excluded = models.JSONField(default=list)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "signature"], name="personal_community_mark")]
