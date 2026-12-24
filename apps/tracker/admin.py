from django.contrib import admin

from .models import Application, Company, Interview, StatusChange


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ["name", "owner", "location", "created_at"]
    search_fields = ["name", "location"]
    list_select_related = ["owner"]


class StatusChangeInline(admin.TabularInline):
    model = StatusChange
    extra = 0
    readonly_fields = ["from_status", "to_status", "changed_at"]
    can_delete = False


class InterviewInline(admin.TabularInline):
    model = Interview
    extra = 0


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ["role_title", "company", "owner", "status", "work_mode", "applied_on"]
    list_filter = ["status", "work_mode"]
    search_fields = ["role_title", "company__name"]
    list_select_related = ["company", "owner"]
    inlines = [InterviewInline, StatusChangeInline]


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ["round_name", "application", "scheduled_at", "outcome"]
    list_filter = ["outcome"]
    list_select_related = ["application__company"]
