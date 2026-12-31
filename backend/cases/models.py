from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email, RegexValidator
from django.db import models
from django.db.models import F, Q
from django.utils import timezone


def validate_timezone(value):
    try:
        ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError):
        raise ValidationError("Enter a valid IANA time zone.")


def case_number():
    return f"CS-{uuid4().hex[:12].upper()}"


def enum_check(field, choices):
    return models.CheckConstraint(
        condition=Q(**{f"{field}__in": choices.values}),
        name=f"%(class)s_{field}_valid",
    )


def chronological(start, end="ended_at"):
    return models.CheckConstraint(
        condition=Q(**{f"{end}__gte": F(start)}), name="%(class)s_dates_ordered"
    )


class StaffProfile(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    display_title = models.CharField(max_length=120)
    timezone = models.CharField(max_length=64, default="America/New_York",
                                validators=[validate_timezone])

    def __str__(self):
        return self.user.get_full_name() or self.user.get_username()


class Constituent(models.Model):
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT,
                                   null=True, blank=True, editable=False)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    preferred_name = models.CharField(max_length=100, blank=True)
    preferred_language = models.CharField(max_length=80)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["last_name", "first_name"])]

    def __str__(self):
        return f"{self.last_name}, {self.first_name} (#{self.pk})"


class ContactType(models.TextChoices):
    PHONE = "phone", "Phone"
    EMAIL = "email", "Email"


class ConstituentContact(models.Model):
    constituent = models.ForeignKey(Constituent, models.PROTECT, related_name="contacts")
    contact_type = models.CharField(max_length=10, choices=ContactType)
    value = models.CharField(max_length=254)
    is_primary = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [enum_check("contact_type", ContactType)]

    def clean(self):
        if not self.value:
            return
        try:
            if self.contact_type == ContactType.EMAIL:
                validate_email(self.value)
            elif self.contact_type == ContactType.PHONE:
                RegexValidator(r"^\+?[\d ().-]*\d[\d ().-]*$", "Enter a phone number.")(self.value)
        except ValidationError as error:
            raise ValidationError({"value": error})


class ConstituentAddress(models.Model):
    constituent = models.ForeignKey(Constituent, models.PROTECT, related_name="addresses")
    address_line_1 = models.CharField(max_length=200)
    address_line_2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20)
    is_primary = models.BooleanField(default=False)
    valid_from = models.DateField()
    valid_until = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "constituent addresses"
        constraints = [chronological("valid_from", "valid_until")]


class CaseCategory(models.Model):
    name = models.CharField(max_length=120, unique=True)
    parent = models.ForeignKey("self", models.PROTECT, null=True, blank=True,
                               related_name="children")
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "case categories"
        constraints = [models.CheckConstraint(condition=~Q(parent=F("id")),
                                              name="category_not_self")]

    def clean(self):
        seen = {self.pk}
        current = self.parent_id
        while current:
            if current in seen:
                raise ValidationError({"parent": "Category hierarchy contains a cycle."})
            seen.add(current)
            current = CaseCategory.objects.filter(pk=current).values_list("parent_id", flat=True).first()

    def __str__(self):
        return self.name


class Agency(models.Model):
    name = models.CharField(max_length=200, unique=True)
    abbreviation = models.CharField(max_length=30)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "agencies"

    def __str__(self):
        return self.name


class Status(models.TextChoices):
    NEW = "new", "New"
    OPEN = "open", "Open"
    CLOSED = "closed", "Closed"


class Priority(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"


class Case(models.Model):
    case_number = models.CharField(max_length=32, default=case_number, unique=True, editable=False)
    primary_constituent = models.ForeignKey(Constituent, models.PROTECT, related_name="cases")
    category = models.ForeignKey(CaseCategory, models.PROTECT, related_name="cases")
    agencies = models.ManyToManyField(Agency, through="CaseAgency", related_name="cases")
    title = models.CharField(max_length=200)
    description = models.TextField()
    issue_location = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.NEW)
    priority = models.CharField(max_length=10, choices=Priority, default=Priority.MEDIUM)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    opened_at = models.DateTimeField(default=timezone.now)
    closed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["status", "-opened_at"])]
        constraints = [
            enum_check("priority", Priority), enum_check("status", Status),
            chronological("opened_at", "closed_at"),
            models.CheckConstraint(
                condition=Q(status="closed", closed_at__isnull=False)
                | (~Q(status="closed") & Q(closed_at__isnull=True)),
                name="case_closed_timestamp",
            ),
        ]

    def __str__(self):
        return f"{self.case_number} · {self.title}"


class Relationship(models.TextChoices):
    LEAD = "lead", "Lead"
    SUPPORTING = "supporting", "Supporting"
    REFERRED = "referred_to", "Referred To"


class CaseAgency(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="agency_links")
    agency = models.ForeignKey(Agency, models.PROTECT)
    relationship_type = models.CharField(max_length=16, choices=Relationship)
    added_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "case agencies"
        constraints = [
            enum_check("relationship_type", Relationship), chronological("added_at"),
            models.UniqueConstraint(fields=["case", "agency"], condition=Q(ended_at=None),
                                    name="unique_active_case_agency"),
        ]


class CaseOwnership(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="ownerships")
    staff = models.ForeignKey(StaffProfile, models.PROTECT, related_name="ownerships")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    reason = models.TextField()

    class Meta:
        constraints = [
            chronological("started_at"),
            models.UniqueConstraint(fields=["case"], condition=Q(ended_at=None),
                                    name="unique_active_owner"),
        ]


class Outcome(models.TextChoices):
    RESOLVED = "resolved", "Resolved"
    PARTIAL = "partially_resolved", "Partially resolved"
    REFERRED = "referred", "Referred"
    UNRESOLVED = "unresolved", "Unresolved"
    WITHDRAWN = "withdrawn", "Withdrawn"


class CaseStatusEvent(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="status_events")
    from_status = models.CharField(max_length=10, choices=Status, blank=True)
    to_status = models.CharField(max_length=10, choices=Status)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT)
    changed_at = models.DateTimeField(default=timezone.now)
    reason = models.TextField()
    outcome = models.CharField(max_length=24, choices=Outcome, blank=True)
    outcome_evidence_note = models.TextField(blank=True)

    class Meta:
        indexes = [models.Index(fields=["case", "-changed_at"])]
        constraints = [
            enum_check("to_status", Status),
            models.CheckConstraint(
                condition=Q(from_status="", to_status="new")
                | Q(from_status="new", to_status__in=["open", "closed"])
                | Q(from_status="open", to_status="closed")
                | Q(from_status="closed", to_status="open"),
                name="valid_status_transition",
            ),
            models.UniqueConstraint(fields=["case"], condition=Q(from_status=""),
                                    name="one_initial_event"),
            models.CheckConstraint(condition=~Q(reason=""), name="status_reason_required"),
            models.CheckConstraint(
                condition=Q(to_status="closed", outcome__in=Outcome.values)
                | (~Q(to_status="closed") & Q(outcome="")),
                name="closure_outcome_required",
            ),
        ]


class ActivityType(models.TextChoices):
    NOTE = "internal_note", "Internal note"
    STAFF = "staff_action", "Staff action"
    AGENCY = "agency_update", "Agency update"
    CONSTITUENT = "constituent_update", "Constituent update"
    ATTEMPT = "attempted_contact", "Attempted contact"
    RECEIVED = "received_correspondence", "Received correspondence"
    SENT = "sent_correspondence", "Sent correspondence"
    STATUS = "status_change", "Status change"
    OTHER = "other", "Other"


class Direction(models.TextChoices):
    INBOUND = "inbound", "Inbound"
    OUTBOUND = "outbound", "Outbound"
    INTERNAL = "internal", "Internal"


class ContactResult(models.TextChoices):
    REACHED = "reached", "Reached"
    NOT_REACHED = "not_reached", "Not reached"


class CaseActivity(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="activities")
    activity_type = models.CharField(max_length=32, choices=ActivityType)
    actor_user = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True)
    direction = models.CharField(max_length=10, choices=Direction)
    summary = models.CharField(max_length=255)
    detail = models.TextField(blank=True)
    contact_result = models.CharField(max_length=16, choices=ContactResult, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "case activities"
        indexes = [models.Index(fields=["case", "-occurred_at"])]
        constraints = [
            enum_check("activity_type", ActivityType), enum_check("direction", Direction),
            models.CheckConstraint(condition=Q(contact_result__in=["", *ContactResult.values]),
                                   name="contact_result_valid"),
        ]
