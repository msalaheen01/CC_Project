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
    development = models.CharField(max_length=160, blank=True)
    management = models.CharField(max_length=160, blank=True)
    safety_concern = models.BooleanField(default=False)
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
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    off_hours = models.BooleanField(null=True, blank=True)
    expected_shift = models.DateTimeField(null=True, blank=True)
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


class Evidence(models.TextChoices):
    NONE = "", "Unclassified"
    CONFIRMED = "confirmed", "Constituent received update"
    PROXY = "proxy", "Substantive update sent, delivery unverified"
    RESPONSE = "response", "Substantive agency response"
    OUTREACH = "outreach", "Agency contacted"


class CaseActivity(models.Model):
    evidence = models.CharField(max_length=12, choices=Evidence, blank=True)
    dependency = models.ForeignKey("CaseDependency", models.PROTECT, null=True, blank=True)
    case = models.ForeignKey(Case, models.PROTECT, related_name="activities")
    activity_type = models.CharField(max_length=32, choices=ActivityType)
    actor_user = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, null=True, blank=True)
    direction = models.CharField(max_length=10, choices=Direction)
    summary = models.CharField(max_length=255)
    detail = models.TextField(blank=True)
    contact_result = models.CharField(max_length=16, choices=ContactResult, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now)
    recorded_at = models.DateTimeField(auto_now_add=True)

    def clean(self):
        agency = self.evidence in ("response", "outreach")
        if agency != bool(self.dependency_id):
            raise ValidationError("Only agency evidence requires a dependency.")
        if not self.evidence:
            return
        if self.contact_result == "not_reached" or self.activity_type in ("attempted_contact", "internal_note"):
            raise ValidationError("Notes and failed attempts cannot establish communication.")
        if agency and not CaseDependency.objects.filter(
            case_id=self.case_id, pk=self.dependency_id, party="agency", resolved_at=None,
            created_at__lte=self.occurred_at,
        ).exists():
            raise ValidationError("Select an outstanding agency dependency on this case.")
        direction = "inbound" if self.evidence == "response" else "outbound"
        types = {
            "response": ("agency_update", "received_correspondence"),
            "outreach": ("staff_action", "sent_correspondence", "agency_update"),
            "confirmed": ("constituent_update", "sent_correspondence"),
            "proxy": ("constituent_update", "sent_correspondence"),
        }
        if self.direction != direction or self.activity_type not in types.get(self.evidence, ()):
            raise ValidationError("Communication evidence must match the activity type and direction.")
        if self.evidence == "confirmed" and self.contact_result != "reached":
            raise ValidationError("Confirmed delivery requires a reached contact.")

    class Meta:
        verbose_name_plural = "case activities"
        indexes = [models.Index(fields=["case", "-occurred_at"])]
        constraints = [
            enum_check("activity_type", ActivityType), enum_check("direction", Direction),
            models.CheckConstraint(condition=Q(contact_result__in=["", *ContactResult.values]),
                                   name="contact_result_valid"),
        ]


class Party(models.TextChoices):
    AGENCY = "agency", "Agency"
    CONSTITUENT = "constituent", "Constituent"
    STAFF = "staff", "Staff member"
    THIRD = "third_party", "Third party"


class CaseDependency(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="dependencies")
    party = models.CharField(max_length=16, choices=Party)
    agency = models.ForeignKey(Agency, models.PROTECT, null=True, blank=True)
    description = models.TextField()
    created_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(blank=True, null=True)
    resolution_notes = models.TextField(blank=True)

    class Meta:
        constraints = [
            enum_check("party", Party), chronological("created_at", "resolved_at"),
            models.CheckConstraint(
                condition=Q(party="agency", agency__isnull=False)
                | (~Q(party="agency") & Q(agency=None)), name="dependency_agency_party"),
            models.CheckConstraint(
                condition=Q(resolved_at=None, resolution_notes="")
                | (Q(resolved_at__isnull=False) & ~Q(resolution_notes="")),
                name="dependency_resolution_notes"),
        ]


class TaskType(models.TextChoices):
    AGENCY = "agency_follow_up", "Agency follow-up"
    UPDATE = "constituent_update", "Constituent update"
    DOCUMENT = "document_request", "Document request"
    REVIEW = "case_review", "Case review"
    APPOINTMENT = "appointment", "Appointment"
    ESCALATION = "escalation", "Escalation"
    OTHER = "other", "Other"


class TaskStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    STARTED = "in_progress", "In progress"
    COMPLETED = "completed", "Completed"
    CANCELLED = "cancelled", "Cancelled"


ACTIVE_TASKS = (TaskStatus.PENDING, TaskStatus.STARTED)


class CaseTask(models.Model):
    commitment = models.BooleanField(default=False)
    case = models.ForeignKey(Case, models.PROTECT, related_name="tasks")
    staff = models.ForeignKey(StaffProfile, models.PROTECT, related_name="tasks")
    dependency = models.ForeignKey(CaseDependency, models.PROTECT, blank=True, null=True)
    title = models.CharField(max_length=200)
    instructions = models.TextField(blank=True)
    task_type = models.CharField(max_length=24, choices=TaskType)
    status = models.CharField(max_length=16, choices=TaskStatus, default=TaskStatus.PENDING)
    created_at = models.DateTimeField(default=timezone.now)
    actionable_at = models.DateTimeField(default=timezone.now)
    due_at = models.DateTimeField()
    hard_deadline = models.DateTimeField(null=True, blank=True)
    estimated_minutes = models.PositiveIntegerField()
    completed_at = models.DateTimeField(null=True, blank=True)
    completed_by = models.ForeignKey(StaffProfile, models.PROTECT, null=True, blank=True,
                                     related_name="completed_tasks")
    cancellation_reason = models.TextField(blank=True)

    class Meta:
        indexes = [models.Index(fields=["staff", "status", "due_at"]),
                   models.Index(fields=["case", "status"]), models.Index(fields=["due_at"])]
        constraints = [
            enum_check("task_type", TaskType), enum_check("status", TaskStatus),
            models.CheckConstraint(condition=Q(due_at__gte=F("actionable_at")), name="task_due_order"),
            models.CheckConstraint(condition=Q(hard_deadline__gte=F("due_at")), name="task_deadline_order"),
            chronological("created_at", "completed_at"),
            models.CheckConstraint(condition=Q(estimated_minutes__gt=0), name="positive_estimate"),
            models.CheckConstraint(
                condition=Q(status="completed", completed_at__isnull=False,
                            completed_by__isnull=False, cancellation_reason="")
                | Q(status__in=ACTIVE_TASKS, completed_at=None, completed_by=None, cancellation_reason="")
                | (Q(status="cancelled", completed_at=None, completed_by=None)
                   & ~Q(cancellation_reason="")), name="task_disposition"),
        ]

    def clean(self):
        if self.dependency_id and not CaseDependency.objects.filter(
            pk=self.dependency_id, case_id=self.case_id
        ).exists():
            raise ValidationError({"dependency": "Select a dependency on this case."})

    @property
    def overdue(self):
        return self.status in ACTIVE_TASKS and self.due_at < timezone.now()


class CaseReview(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="reviews")
    reviewer = models.ForeignKey(StaffProfile, models.PROTECT)
    reviewed_at = models.DateTimeField(default=timezone.now)
    assessment = models.TextField()
    next_action = models.TextField()

    class Meta:
        indexes = [models.Index(fields=["case", "-reviewed_at"])]
        constraints = [models.CheckConstraint(condition=~Q(assessment="") & ~Q(next_action=""),
                                              name="review_content")]


class TaskDeferral(models.Model):
    task = models.ForeignKey(CaseTask, models.PROTECT, related_name="deferrals")
    previous_due = models.DateTimeField()
    revised_due = models.DateTimeField()
    staff = models.ForeignKey(StaffProfile, models.PROTECT)
    deferred_at = models.DateTimeField(default=timezone.now)
    reason = models.TextField()

    class Meta:
        constraints = [models.CheckConstraint(
            condition=Q(revised_due__gt=F("previous_due")) & ~Q(reason=""),
            name="later_due_with_reason")]


class FlagType(models.TextChoices):
    REFERRAL = "cm_referral", "CM referral"
    MONITORING = "cm_monitoring", "CM monitoring"


class CaseFlag(models.Model):
    case = models.ForeignKey(Case, models.PROTECT, related_name="flags")
    flag_type = models.CharField(max_length=16, choices=FlagType)
    applied_by = models.ForeignKey(StaffProfile, models.PROTECT, related_name="flags_applied")
    applied_at = models.DateTimeField(default=timezone.now)
    reason = models.TextField()
    removed_by = models.ForeignKey(StaffProfile, models.PROTECT, null=True, blank=True,
                                   related_name="flags_removed")
    removed_at = models.DateTimeField(null=True, blank=True)
    removal_reason = models.TextField(blank=True)

    class Meta:
        constraints = [
            enum_check("flag_type", FlagType), chronological("applied_at", "removed_at"),
            models.UniqueConstraint(fields=["case", "flag_type"], condition=Q(removed_at=None),
                                    name="one_active_flag"),
            models.CheckConstraint(condition=~Q(reason="") & (
                Q(removed_at=None, removed_by=None, removal_reason="")
                | (Q(removed_at__isnull=False, removed_by__isnull=False) & ~Q(removal_reason=""))
            ), name="flag_audit"),
        ]


class WorkShift(models.Model):
    staff = models.ForeignKey(StaffProfile, models.PROTECT, related_name="shifts")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    available_minutes = models.PositiveIntegerField()

    class Meta:
        indexes = [models.Index(fields=["staff", "starts_at"])]
        constraints = [models.CheckConstraint(condition=Q(ends_at__gt=F("starts_at")),
                                              name="positive_shift")]

    def clean(self):
        if not self.starts_at or not self.ends_at:
            return
        if self.available_minutes is not None and self.available_minutes * 60 > (
            self.ends_at - self.starts_at
        ).total_seconds():
            raise ValidationError({"available_minutes": "Capacity exceeds the shift duration."})
        if WorkShift.objects.filter(staff_id=self.staff_id, starts_at__lt=self.ends_at,
                                    ends_at__gt=self.starts_at).exclude(pk=self.pk).exists():
            raise ValidationError("This shift overlaps another shift.")
