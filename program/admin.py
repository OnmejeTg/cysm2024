from django.contrib import admin
from import_export.admin import ImportExportModelAdmin

from .export_utils import ProgramYearExportMixin
from .models import Program, ProgramAuthentication, ProgramRegistration
from .resources import (
    ProgramAuthenticationResource,
    ProgramRegistrationResource,
    ProgramResource,
)


class ProgramStartYearFilter(admin.SimpleListFilter):
    title = "Program Year"
    parameter_name = "program_year"

    def lookups(self, request, model_admin):
        years = Program.objects.dates("start_datetime", "year", order="DESC")
        return [(str(d.year), str(d.year)) for d in years]

    def queryset(self, request, queryset):
        if self.value():
            try:
                year_int = int(self.value())
            except (TypeError, ValueError):
                return queryset.none()
            return queryset.filter(start_datetime__year=year_int)
        return queryset


class RelatedProgramYearFilter(admin.SimpleListFilter):
    title = "Program Year"
    parameter_name = "program_year"

    def lookups(self, request, model_admin):
        years = Program.objects.dates("start_datetime", "year", order="DESC")
        return [(str(d.year), str(d.year)) for d in years]

    def queryset(self, request, queryset):
        if self.value():
            try:
                year_int = int(self.value())
            except (TypeError, ValueError):
                return queryset.none()
            return queryset.filter(program__start_datetime__year=year_int)
        return queryset


class ProgramRegDateYearFilter(admin.SimpleListFilter):
    title = "Registration Year"
    parameter_name = "reg_year"

    def lookups(self, request, model_admin):
        years = ProgramRegistration.objects.dates("created_at", "year", order="DESC")
        return [(str(d.year), str(d.year)) for d in years]

    def queryset(self, request, queryset):
        if self.value():
            try:
                year_int = int(self.value())
            except (TypeError, ValueError):
                return queryset.none()
            return queryset.filter(created_at__year=year_int)
        return queryset


@admin.register(Program)
class ProgramAdmin(ProgramYearExportMixin, ImportExportModelAdmin):
    list_display = (
        "name",
        "get_program_year",
        "start_datetime",
        "end_datetime",
        "theme",
        "scripture_reference",
    )
    search_fields = ("name", "theme", "scripture_reference", "description")
    list_filter = (ProgramStartYearFilter,)
    resource_class = ProgramResource
    program_year_lookup = "start_datetime__year"

    def get_program_year(self, obj):
        return obj.start_datetime.year if obj.start_datetime else ""

    get_program_year.short_description = "Program Year"


@admin.register(ProgramRegistration)
class ProgramRegistrationAdmin(ProgramYearExportMixin, ImportExportModelAdmin):
    list_display = (
        "get_cys_code",
        "get_surname",
        "get_other_name",
        "get_email",
        "get_phone",
        "program",
        "get_program_year",
        "registered_by",
        "created_at",
    )
    search_fields = (
        "attendee__surname",
        "attendee__other_name",
        "attendee__email",
        "attendee__phone",
        "attendee__cys_code",
        "program__name",
    )
    list_filter = (RelatedProgramYearFilter, "program", ProgramRegDateYearFilter)
    list_select_related = ("attendee", "program", "registered_by__attendee")
    resource_class = ProgramRegistrationResource
    program_year_lookup = "program__start_datetime__year"

    def get_cys_code(self, obj):
        return obj.attendee.cys_code

    get_cys_code.short_description = "CYS Code"

    def get_surname(self, obj):
        return obj.attendee.surname

    get_surname.short_description = "Surname"

    def get_other_name(self, obj):
        return obj.attendee.other_name

    get_other_name.short_description = "Other Name"

    def get_email(self, obj):
        return obj.attendee.email

    get_email.short_description = "Email"

    def get_phone(self, obj):
        return obj.attendee.phone

    get_phone.short_description = "Phone"

    def get_program_year(self, obj):
        return (
            obj.program.start_datetime.year
            if obj.program and obj.program.start_datetime
            else ""
        )

    get_program_year.short_description = "Program Year"


@admin.register(ProgramAuthentication)
class ProgramAuthenticationAdmin(ProgramYearExportMixin, ImportExportModelAdmin):
    list_display = (
        "get_cys_code",
        "attendee",
        "program",
        "get_program_year",
        "created_at",
    )
    search_fields = (
        "attendee__surname",
        "attendee__other_name",
        "attendee__cys_code",
        "program__name",
    )
    list_filter = (RelatedProgramYearFilter, "program")
    list_select_related = ("attendee", "program")
    resource_class = ProgramAuthenticationResource
    program_year_lookup = "program__start_datetime__year"

    def get_cys_code(self, obj):
        return obj.attendee.cys_code

    get_cys_code.short_description = "CYS Code"

    def get_program_year(self, obj):
        return (
            obj.program.start_datetime.year
            if obj.program and obj.program.start_datetime
            else ""
        )

    get_program_year.short_description = "Program Year"
