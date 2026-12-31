from django.contrib import admin

from . import models
from .services import create_case


class ProtectedAdmin(admin.ModelAdmin):
    list_select_related = True

    def has_delete_permission(self, request, obj=None):
        return False


class AppendOnlyAdmin(ProtectedAdmin):
    def has_change_permission(self, request, obj=None):
        return False


class HistoryAdmin(AppendOnlyAdmin):
    def has_add_permission(self, request):
        return False


@admin.register(models.StaffProfile)
class StaffAdmin(ProtectedAdmin):
    list_display = ("user", "display_title", "timezone")
    search_fields = ("user__username", "user__last_name", "display_title")
    list_filter = ("timezone",)


@admin.register(models.Constituent)
class ConstituentAdmin(ProtectedAdmin):
    list_display = ("first_name", "last_name", "preferred_name", "preferred_language")
    search_fields = ("first_name", "last_name", "preferred_name")
    list_filter = ("preferred_language",)


@admin.register(models.ConstituentContact)
class ContactAdmin(ProtectedAdmin):
    list_display = ("constituent", "contact_type", "value", "is_primary", "is_active")
    search_fields = ("constituent__last_name", "value")
    list_filter = ("contact_type", "is_active", "is_primary")


@admin.register(models.ConstituentAddress)
class AddressAdmin(ProtectedAdmin):
    list_display = ("constituent", "address_line_1", "city", "valid_from", "valid_until")
    search_fields = ("constituent__last_name", "address_line_1", "postal_code")
    list_filter = ("is_primary", "state")


@admin.register(models.CaseCategory)
class CategoryAdmin(ProtectedAdmin):
    list_display = ("name", "parent", "is_active")
    search_fields = ("name",)
    list_filter = ("is_active", "parent")


@admin.register(models.Agency)
class AgencyAdmin(ProtectedAdmin):
    list_display = ("name", "abbreviation", "is_active")
    search_fields = ("name", "abbreviation")
    list_filter = ("is_active",)


@admin.register(models.Case)
class CaseAdmin(ProtectedAdmin):
    list_display = ("case_number", "title", "primary_constituent", "status", "priority", "category")
    search_fields = ("case_number", "title", "primary_constituent__last_name")
    list_filter = ("status", "priority", "category")
    readonly_fields = ("case_number", "created_by", "opened_at", "closed_at", "updated_at", "status")
    autocomplete_fields = ("primary_constituent", "category")

    def save_model(self, request, obj, form, change):
        if change:
            obj.save(update_fields=[*form.changed_data, "updated_at"])
        else:
            create_case(obj, created_by=request.user)


@admin.register(models.CaseAgency)
class LinkAdmin(ProtectedAdmin):
    list_display = ("case", "agency", "relationship_type", "added_at", "ended_at")
    search_fields = ("case__case_number", "agency__name")
    list_filter = ("relationship_type", "agency")

    def get_readonly_fields(self, request, obj=None):
        if not obj:
            return ()
        fields = ("case", "agency", "relationship_type", "added_at")
        return fields + ("ended_at",) if obj.ended_at else fields


@admin.register(models.CaseOwnership)
class OwnerAdmin(HistoryAdmin):
    list_display = ("case", "staff", "assigned_by", "started_at", "ended_at")
    search_fields = ("case__case_number", "staff__user__username")
    list_filter = ("staff", "started_at")


@admin.register(models.CaseStatusEvent)
class StatusAdmin(HistoryAdmin):
    list_display = ("case", "from_status", "to_status", "outcome", "changed_by", "changed_at")
    search_fields = ("case__case_number", "reason")
    list_filter = ("to_status", "outcome")


@admin.register(models.CaseActivity)
class ActivityAdmin(AppendOnlyAdmin):
    list_display = ("case", "activity_type", "direction", "contact_result", "summary", "occurred_at")
    search_fields = ("case__case_number", "summary")
    list_filter = ("activity_type", "direction", "contact_result")


for model, columns in (
    (models.CaseTask, ("case", "title", "staff", "status", "due_at")),
    (models.CaseDependency, ("case", "party", "description", "resolved_at")),
    (models.CaseReview, ("case", "reviewer", "reviewed_at")),
    (models.TaskDeferral, ("task", "previous_due", "revised_due", "staff")),
    (models.CaseFlag, ("case", "flag_type", "applied_at", "removed_at")),
    (models.WorkShift, ("staff", "starts_at", "ends_at", "available_minutes")),
):
    admin.site.register(model, HistoryAdmin, list_display=columns)
