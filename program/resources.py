from import_export import fields, resources

from .models import Program, ProgramAuthentication, ProgramRegistration


class ProgramResource(resources.ModelResource):
    program_year = fields.Field(column_name="Program Year", readonly=True)

    class Meta:
        model = Program
        fields = (
            "name",
            "program_year",
            "start_datetime",
            "end_datetime",
            "theme",
            "scripture_reference",
            "description",
        )
        export_order = (
            "name",
            "program_year",
            "start_datetime",
            "end_datetime",
            "theme",
            "scripture_reference",
            "description",
        )

    def __init__(self, program_year=None, **kwargs):
        super().__init__(**kwargs)
        self.selected_program_year = str(program_year) if program_year else None

    def dehydrate_program_year(self, obj):
        return str(obj.start_datetime.year) if obj.start_datetime else ""


class ProgramRegistrationResource(resources.ModelResource):
    surname = fields.Field(attribute="attendee__surname", column_name="Surname")
    other_name = fields.Field(
        attribute="attendee__other_name", column_name="Other Name"
    )
    email = fields.Field(attribute="attendee__email", column_name="Email")
    phone = fields.Field(attribute="attendee__phone", column_name="Phone")
    cys_code = fields.Field(attribute="attendee__cys_code", column_name="CYS Code")
    church = fields.Field(attribute="attendee__church", column_name="Church")
    program = fields.Field(attribute="program__name", column_name="Program")
    program_year = fields.Field(column_name="Program Year", readonly=True)
    registered_at = fields.Field(attribute="created_at", column_name="Registered At")

    class Meta:
        model = ProgramRegistration
        fields = (
            "surname",
            "other_name",
            "email",
            "phone",
            "cys_code",
            "church",
            "program",
            "program_year",
            "registered_at",
        )
        export_order = (
            "surname",
            "other_name",
            "email",
            "phone",
            "cys_code",
            "church",
            "program",
            "program_year",
            "registered_at",
        )

    def __init__(self, program_year=None, **kwargs):
        super().__init__(**kwargs)
        self.selected_program_year = str(program_year) if program_year else None

    def dehydrate_program_year(self, obj):
        if obj.program and obj.program.start_datetime:
            return str(obj.program.start_datetime.year)
        return ""


class ProgramAuthenticationResource(resources.ModelResource):
    surname = fields.Field(attribute="attendee__surname", column_name="Surname")
    other_name = fields.Field(
        attribute="attendee__other_name", column_name="Other Name"
    )
    email = fields.Field(attribute="attendee__email", column_name="Email")
    phone = fields.Field(attribute="attendee__phone", column_name="Phone")
    cys_code = fields.Field(attribute="attendee__cys_code", column_name="CYS Code")
    church = fields.Field(attribute="attendee__church", column_name="Church")
    program = fields.Field(attribute="program__name", column_name="Program")
    program_year = fields.Field(column_name="Program Year", readonly=True)
    authenticated_at = fields.Field(
        attribute="created_at", column_name="Authenticated At"
    )

    class Meta:
        model = ProgramAuthentication
        fields = (
            "surname",
            "other_name",
            "email",
            "phone",
            "cys_code",
            "church",
            "program",
            "program_year",
            "authenticated_at",
        )
        export_order = (
            "surname",
            "other_name",
            "email",
            "phone",
            "cys_code",
            "church",
            "program",
            "program_year",
            "authenticated_at",
        )

    def __init__(self, program_year=None, **kwargs):
        super().__init__(**kwargs)
        self.selected_program_year = str(program_year) if program_year else None

    def dehydrate_program_year(self, obj):
        if obj.program and obj.program.start_datetime:
            return str(obj.program.start_datetime.year)
        return ""
