from import_export import resources, fields

from .models import Attendee, Registrar


class AttendeeResource(resources.ModelResource):
    program_year = fields.Field(column_name="Program Year", readonly=True)

    class Meta:
        model = Attendee
        fields = (
            "surname",
            "other_name",
            "email",
            "phone",
            "cys_code",
            "church",
            "program_year",
        )
        export_order = (
            "surname",
            "other_name",
            "email",
            "phone",
            "cys_code",
            "church",
            "program_year",
        )

    def __init__(self, program_year=None, **kwargs):
        super().__init__(**kwargs)
        self.selected_program_year = str(program_year) if program_year else None

    def dehydrate_program_year(self, attendee):
        years = sorted(
            {
                reg.program.start_datetime.year
                for reg in attendee.programregistration_set.all()
                if reg.program and reg.program.start_datetime
            }
        )
        if self.selected_program_year:
            try:
                selected_int = int(self.selected_program_year)
            except (TypeError, ValueError):
                selected_int = None
            if selected_int is not None and selected_int in years:
                return str(selected_int)
        return ", ".join(str(y) for y in years)


class RegistrarResource(resources.ModelResource):
    surname = fields.Field(attribute="attendee__surname", column_name="Surname")
    other_name = fields.Field(attribute="attendee__other_name", column_name="Other Name")
    email = fields.Field(attribute="attendee__email", column_name="Email")
    phone = fields.Field(attribute="attendee__phone", column_name="Phone")

    class Meta:
        model = Registrar
        fields = ("surname", "other_name", "email", "phone", "reg_id")
        export_order = ("surname", "other_name", "email", "phone", "reg_id")
