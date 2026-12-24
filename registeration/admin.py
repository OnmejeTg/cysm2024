from django.contrib import admin
from import_export.admin import ImportExportModelAdmin

from program.export_utils import ProgramYearExportMixin
from program.models import Program

from .models import Attendee, Registrar
from .resources import AttendeeResource, RegistrarResource


class ProgramYearFilter(admin.SimpleListFilter):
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
            return queryset.filter(
                programregistration__program__start_datetime__year=year_int
            ).distinct()
        return queryset


class ProgramFilter(admin.SimpleListFilter):
    title = "Program"
    parameter_name = "program"

    def lookups(self, request, model_admin):
        programs = Program.objects.order_by("-start_datetime")
        return [(str(p.id), f"{p.name} ({p.start_datetime.year})") for p in programs]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(
                programregistration__program_id=self.value()
            ).distinct()
        return queryset


class RegistrationYearFilter(admin.SimpleListFilter):
    title = "Registration Year"
    parameter_name = "reg_year"

    def lookups(self, request, model_admin):
        years = Attendee.objects.dates("created_at", "year", order="DESC")
        return [(str(d.year), str(d.year)) for d in years]

    def queryset(self, request, queryset):
        if self.value():
            try:
                year_int = int(self.value())
            except (TypeError, ValueError):
                return queryset.none()
            return queryset.filter(created_at__year=year_int)
        return queryset


class RegistrationDateFilter(admin.SimpleListFilter):
    title = "Specific Registration Date"
    parameter_name = "reg_date"

    def lookups(self, request, model_admin):
        dates = Attendee.objects.dates("created_at", "day", order="DESC")
        return [(date.strftime("%Y-%m-%d"), date.strftime("%d %b, %Y")) for date in dates]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(created_at__date=self.value())
        return queryset


@admin.register(Attendee)
class AttendeeAdmin(ProgramYearExportMixin, ImportExportModelAdmin):
    list_display = (
        "surname",
        "other_name",
        "cys_code",
        "email",
        "phone",
        "get_program_years",
        "created_at",
    )
    search_fields = ("surname", "other_name", "email", "phone", "cys_code", "church")
    list_filter = (
        ProgramYearFilter,
        ProgramFilter,
        RegistrationYearFilter,
        RegistrationDateFilter,
    )
    resource_class = AttendeeResource
    program_year_lookup = "programregistration__program__start_datetime__year"
    program_year_distinct = True

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .prefetch_related("programregistration_set__program")
        )

    def get_program_years(self, obj):
        years = sorted(
            {
                reg.program.start_datetime.year
                for reg in obj.programregistration_set.all()
                if reg.program and reg.program.start_datetime
            }
        )
        return ", ".join(str(y) for y in years)

    get_program_years.short_description = "Program Year"


@admin.register(Registrar)
class RegistrarAdmin(ImportExportModelAdmin):
    list_display = (
        "get_surname",
        "get_other_name",
        "get_email",
        "get_phone",
        "get_created_at",
    )
    search_fields = (
        "attendee__surname",
        "attendee__other_name",
        "attendee__email",
        "attendee__phone",
        "attendee__cys_code",
    )
    resource_class = RegistrarResource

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

    def get_created_at(self, obj):
        return obj.attendee.created_at

    get_created_at.short_description = "Registered At"
