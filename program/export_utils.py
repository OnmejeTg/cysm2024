from django import forms
from import_export.forms import SelectableFieldsExportForm

from .models import Program


class ProgramYearExportForm(SelectableFieldsExportForm):
    """Export form adding a Program Year filter parameter.

    Named ``filter_program_year`` so it does not collide with the normalized
    ``program_year`` selectable column checkbox in ``cleaned_data``.
    """

    filter_program_year = forms.ChoiceField(
        label="Program Year",
        required=False,
        choices=[("", "All Years")],
        help_text=(
            "Select a program year to export only records for that year, "
            "or leave as 'All Years'."
        ),
    )

    def __init__(self, formats, resources, **kwargs):
        super().__init__(formats, resources, **kwargs)
        years = Program.objects.dates("start_datetime", "year", order="DESC")
        self.fields["filter_program_year"].choices = [("", "All Years")] + [
            (str(d.year), str(d.year)) for d in years
        ]
        leading = [
            name
            for name in ("format", "resource", "filter_program_year")
            if name in self.fields
        ]
        self.order_fields(leading)


class ProgramYearExportMixin:
    """Admin mixin syncing the changelist program year filter with exports."""

    export_form_class = ProgramYearExportForm
    program_year_lookup = None
    program_year_distinct = False
    program_year_param = "program_year"

    def _get_selected_program_year(self, request, export_form=None):
        if export_form is not None and getattr(export_form, "cleaned_data", None):
            return str(export_form.cleaned_data.get("filter_program_year") or "")
        if request.method == "POST" and "filter_program_year" in request.POST:
            return str(request.POST.get("filter_program_year") or "")
        return str(request.GET.get(self.program_year_param) or "")

    def init_request_context_data(self, request, form):
        if (
            request.method == "GET"
            and "filter_program_year" in form.fields
            and request.GET.get(self.program_year_param)
        ):
            form.initial["filter_program_year"] = request.GET.get(
                self.program_year_param
            )
        return super().init_request_context_data(request, form)

    def get_export_queryset(self, request):
        if (
            self.program_year_lookup
            and request.method == "POST"
            and "filter_program_year" in request.POST
        ):
            original_get = request.GET
            swapped = False
            try:
                if self.program_year_param in original_get:
                    mutable_get = original_get.copy()
                    mutable_get.pop(self.program_year_param, None)
                    request.GET = mutable_get
                    swapped = True
                queryset = super().get_export_queryset(request)
            finally:
                if swapped:
                    request.GET = original_get

            selected_year = request.POST.get("filter_program_year") or ""
            if selected_year:
                try:
                    year_int = int(selected_year)
                except (TypeError, ValueError):
                    return queryset.none()
                queryset = queryset.filter(**{self.program_year_lookup: year_int})
                if self.program_year_distinct:
                    queryset = queryset.distinct()
            return queryset

        return super().get_export_queryset(request)

    def get_export_resource_kwargs(self, request, **kwargs):
        resource_kwargs = super().get_export_resource_kwargs(request, **kwargs)
        selected_year = self._get_selected_program_year(
            request, export_form=kwargs.get("export_form")
        )
        if selected_year:
            resource_kwargs["program_year"] = selected_year
        return resource_kwargs

    def get_export_filename(self, request, queryset, file_format):
        filename = super().get_export_filename(request, queryset, file_format)
        selected_year = self._get_selected_program_year(request)
        if selected_year:
            dot_idx = filename.rfind(".")
            if dot_idx != -1:
                return f"{filename[:dot_idx]}-{selected_year}{filename[dot_idx:]}"
            return f"{filename}-{selected_year}"
        return filename
