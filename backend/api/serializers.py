from rest_framework import serializers as s
from rest_framework.exceptions import PermissionDenied

from cases import models as m
from cases.services import create_case, assign_owner
from .access import visible_people, visible_cases, role


class Strict:
    def to_internal_value(self, data):
        if hasattr(data, "keys"):
            writable = {name for name, field in self.fields.items() if not field.read_only}
            errors = {key: ["Unknown or read-only field."] for key in data.keys() if key not in writable}
            if errors:
                raise s.ValidationError(errors)
        return super().to_internal_value(data)


class Record(Strict, s.ModelSerializer):
    def get_fields(self):
        fields = super().get_fields()
        if self.instance is not None:
            for key in ("constituent", "primary_constituent", "case"):
                if key in fields:
                    fields[key].read_only = True
        return fields

    def create(self, validated_data):
        obj = self.Meta.model(**validated_data)
        obj.full_clean()
        obj.save()
        return obj

    def update(self, instance, validated_data):
        for key, value in validated_data.items():
            setattr(instance, key, value)
        instance.full_clean()
        fields = list(validated_data)
        if hasattr(instance, "updated_at"):
            fields.append("updated_at")
        instance.save(update_fields=fields)
        return instance


class RecordKey(s.PrimaryKeyRelatedField):
    def to_internal_value(self, data):
        if isinstance(data, bool) or not isinstance(data, (int, str)):
            raise s.ValidationError("Expected a positive integer.")
        pk = s.IntegerField(min_value=1, max_value=2**63 - 1).run_validation(data)
        return super().to_internal_value(pk)


class PersonKey(RecordKey):
    def get_queryset(self):
        return visible_people(self.context["request"])


class CaseKey(RecordKey):
    def get_queryset(self):
        return visible_cases(self.context["request"])


class Person(Record):
    class Meta:
        model = m.Constituent
        fields = ("id", "first_name", "last_name", "preferred_name", "preferred_language",
                  "created_at", "updated_at")

    def create(self, validated_data):
        return super().create(dict(validated_data, created_by=self.context["request"].user))


class Contact(Record):
    constituent = PersonKey()

    class Meta:
        model = m.ConstituentContact
        fields = ("id", "constituent", "contact_type", "value", "is_primary", "is_active", "created_at")


class Address(Record):
    constituent = PersonKey()

    class Meta:
        model = m.ConstituentAddress
        fields = ("id", "constituent", "address_line_1", "address_line_2", "city", "state",
                  "postal_code", "is_primary", "valid_from", "valid_until")


def can_assign_to(request, target_role):
    if request.role == "liaison":
        return target_role == "liaison" and hasattr(request.user, "staffprofile")
    return request.role in ("administrator", "supervisor") and bool(target_role)


class Assignment(Strict, s.Serializer):
    staff = RecordKey(queryset=m.StaffProfile.objects.filter(user__is_active=True))
    reason = s.CharField()

    def validate_staff(self, staff):
        target_role = role(staff.user)
        if not target_role:
            raise s.ValidationError("An API role is required.")
        if not can_assign_to(self.context["request"], target_role):
            raise PermissionDenied("A liaison staff profile can assign only to other liaisons or itself.")
        return staff


class InitialLink(Strict, s.Serializer):
    agency = RecordKey(queryset=m.Agency.objects.filter(is_active=True))
    relationship_type = s.ChoiceField(choices=m.Relationship.choices)


class Case(Record):
    assignment = Assignment(write_only=True, required=False)
    links = InitialLink(many=True, write_only=True, required=False)
    primary_constituent = PersonKey()
    category = RecordKey(queryset=m.CaseCategory.objects.filter(is_active=True))
    agencies = s.SerializerMethodField()
    owner = s.SerializerMethodField()

    def get_agencies(self, obj):
        return sorted(link.agency_id for link in obj.agency_links.all() if link.ended_at is None)

    def get_owner(self, obj):
        return next((row.staff_id for row in obj.ownerships.all() if row.ended_at is None), None)

    class Meta:
        model = m.Case
        fields = ("id", "case_number", "primary_constituent", "category", "title", "description",
                  "issue_location", "development", "management", "safety_concern", "priority", "status", "opened_at", "closed_at", "updated_at",
                  "agencies", "owner", "assignment", "links")
        read_only_fields = ("status", "opened_at", "closed_at")

    def validate(self, attrs):
        if self.instance and ("assignment" in attrs or "links" in attrs):
            raise s.ValidationError("Use the assignment and agency endpoints for existing cases.")
        return attrs

    def create(self, validated_data):
        # Resource.dispatch wraps the entire intake in one transaction.
        user = self.context["request"].user
        links = validated_data.pop("links", [])
        assignment = validated_data.pop("assignment", None)
        case = create_case(m.Case(**validated_data), created_by=user)
        for link in links:
            association = m.CaseAgency(case=case, **link)
            association.full_clean()
            association.save()
        if assignment:
            assign_owner(case, assigned_by=user, **assignment)
        return case


class Activity(Record):
    mail = s.SerializerMethodField()

    def get_mail(self, obj):
        message = getattr(obj, "message", None)
        request = self.context.get("request")
        if message and request and message.thread.mailbox.user_id == request.user.pk:
            return message.thread_id
        return None

    case = CaseKey()
    dependency = RecordKey(queryset=m.CaseDependency.objects.none(), required=False, allow_null=True)

    def get_fields(self):
        fields = super().get_fields()
        if "request" in self.context:
            fields["dependency"].queryset = m.CaseDependency.objects.filter(
                case__in=visible_cases(self.context["request"]))
        return fields

    class Meta:
        model = m.CaseActivity
        fields = ("id", "case", "activity_type", "actor_user", "direction", "summary", "detail",
                  "contact_result", "occurred_at", "recorded_at", "evidence", "dependency", "mail")
        read_only_fields = ("actor_user",)

    def validate_activity_type(self, value):
        if value == m.ActivityType.STATUS:
            raise s.ValidationError("Use a status action.")
        return value

    def create(self, validated_data):
        return super().create(dict(validated_data, actor_user=self.context["request"].user))


class Agency(Record):
    class Meta:
        model = m.Agency
        fields = ("id", "name", "abbreviation", "is_active")


class Category(Record):
    parent = RecordKey(queryset=m.CaseCategory.objects.all(), required=False, allow_null=True)

    class Meta:
        model = m.CaseCategory
        fields = ("id", "name", "parent", "is_active")


class Staff(s.ModelSerializer):
    can_assign = s.SerializerMethodField()

    def get_can_assign(self, staff):
        return can_assign_to(self.context["request"], role(staff.user))

    name = s.CharField(source="user.get_full_name", read_only=True)

    class Meta:
        model = m.StaffProfile
        fields = ("id", "name", "display_title", "timezone", "can_assign")


class Ownership(s.ModelSerializer):
    class Meta:
        model = m.CaseOwnership
        fields = ("id", "case", "staff", "assigned_by", "started_at", "ended_at", "reason")


class Event(s.ModelSerializer):
    class Meta:
        model = m.CaseStatusEvent
        fields = ("id", "case", "from_status", "to_status", "changed_by", "changed_at",
                  "reason", "outcome", "outcome_evidence_note")


class Transition(Strict, s.Serializer):
    reason = s.CharField()


class Close(Transition):
    retain_obligations = s.BooleanField(default=False)
    outcome = s.ChoiceField(choices=m.Outcome.choices)
    outcome_evidence_note = s.CharField(required=False, allow_blank=True)


class Link(Record):
    case = CaseKey()
    agency = RecordKey(queryset=m.Agency.objects.filter(is_active=True))

    class Meta:
        model = m.CaseAgency
        fields = ("id", "case", "agency", "relationship_type", "added_at", "ended_at")
        read_only_fields = ("added_at", "ended_at")
        validators = []
