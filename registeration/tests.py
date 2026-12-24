import csv
import io
from datetime import date, datetime

from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from import_export.formats.base_formats import CSV

from program.models import Program, ProgramRegistration
from registeration.models import Attendee


class AdminJazzminAndExportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            username="admin_tester",
            email="admin@example.com",
            password="testpassword123",
        )
        cls.user_1 = User.objects.create_user(username="att1", password="pw")
        cls.user_2 = User.objects.create_user(username="att2", password="pw")
        cls.user_3 = User.objects.create_user(username="att3", password="pw")

        cls.prog_2024_a = Program.objects.create(
            name="Threshing Floor 2024",
            start_datetime=date(2024, 1, 10),
            end_datetime=date(2024, 1, 13),
            theme="For the Master's Use",
        )
        cls.prog_2024_b = Program.objects.create(
            name="Midyear Retreat 2024",
            start_datetime=date(2024, 7, 10),
            end_datetime=date(2024, 7, 12),
            theme="Revival",
        )
        cls.prog_2025 = Program.objects.create(
            name="Youth Summit 2025",
            start_datetime=date(2025, 1, 8),
            end_datetime=date(2025, 1, 11),
            theme="Zealous",
        )

        cls.att_2024_only = Attendee.objects.create(
            attendee_user=cls.user_1,
            cys_code="CYS2024-001",
            surname="Doe",
            other_name="Jane",
            sex="Female",
            email="jane@example.com",
            phone="08011111111",
            state="Benue",
            lga_of_residence="Makurdi",
            town_of_residence="Wurukum",
            church="Mission House",
        )
        cls.att_2025_only = Attendee.objects.create(
            attendee_user=cls.user_2,
            cys_code="CYS2025-001",
            surname="Smith",
            other_name="John",
            sex="Male",
            email="john@example.com",
            phone="08022222222",
            state="Benue",
            lga_of_residence="Makurdi",
            town_of_residence="High Level",
            church="Grace Chapel",
        )
        cls.att_both = Attendee.objects.create(
            attendee_user=cls.user_3,
            cys_code="CYSBOTH-001",
            surname="Gber",
            other_name="Mary",
            sex="Female",
            email="mary@example.com",
            phone="08033333333",
            state="Benue",
            lga_of_residence="Makurdi",
            town_of_residence="North Bank",
            church="Mission House",
        )

        # Backdate created_at so registration year/date filters have distinct values.
        dt_2024 = timezone.make_aware(datetime(2024, 1, 5, 10, 0, 0))
        dt_2025 = timezone.make_aware(datetime(2025, 1, 6, 10, 0, 0))
        Attendee.objects.filter(pk=cls.att_2024_only.pk).update(created_at=dt_2024)
        Attendee.objects.filter(pk=cls.att_2025_only.pk).update(created_at=dt_2025)
        Attendee.objects.filter(pk=cls.att_both.pk).update(created_at=dt_2024)

        # Jane is registered in TWO programs in 2024 to test deduplication.
        ProgramRegistration.objects.create(
            attendee=cls.att_2024_only, program=cls.prog_2024_a
        )
        ProgramRegistration.objects.create(
            attendee=cls.att_2024_only, program=cls.prog_2024_b
        )
        # John is registered only in 2025.
        ProgramRegistration.objects.create(
            attendee=cls.att_2025_only, program=cls.prog_2025
        )
        # Mary is registered in both 2024 and 2025.
        ProgramRegistration.objects.create(
            attendee=cls.att_both, program=cls.prog_2024_a
        )
        ProgramRegistration.objects.create(
            attendee=cls.att_both, program=cls.prog_2025
        )

    def setUp(self):
        self.client.force_login(self.admin_user)
        self.csv_format_idx = self._get_csv_format_index()

    def _get_csv_format_index(self):
        from import_export.admin import ExportMixin

        for idx, fmt in enumerate(ExportMixin().get_export_formats()):
            if fmt is CSV or fmt().get_title() == "csv":
                return str(idx)
        raise AssertionError("CSV export format not found")

    def _parse_csv(self, response):
        content = response.content.decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(content)))

    def test_jazzmin_installed_and_renders_admin_pages(self):
        self.assertLess(
            settings.INSTALLED_APPS.index("jazzmin"),
            settings.INSTALLED_APPS.index("django.contrib.admin"),
        )
        for url_name in (
            "admin:index",
            "admin:registeration_attendee_changelist",
            "admin:program_program_changelist",
            "admin:program_programregistration_changelist",
        ):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, url_name)
            body = resp.content.decode("utf-8")
            self.assertTrue("jazzmin" in body or "adminlte" in body.lower(), url_name)

    def test_attendee_changelist_filters(self):
        url = reverse("admin:registeration_attendee_changelist")

        resp = self.client.get(url, {"program_year": "2024"})
        self.assertEqual(resp.status_code, 200)
        pks = list(resp.context["cl"].queryset.values_list("pk", flat=True))
        self.assertCountEqual(pks, [self.att_2024_only.pk, self.att_both.pk])

        resp = self.client.get(url, {"program": str(self.prog_2025.pk)})
        pks = list(resp.context["cl"].queryset.values_list("pk", flat=True))
        self.assertCountEqual(pks, [self.att_2025_only.pk, self.att_both.pk])

        resp = self.client.get(url, {"reg_year": "2025"})
        pks = list(resp.context["cl"].queryset.values_list("pk", flat=True))
        self.assertCountEqual(pks, [self.att_2025_only.pk])

        resp = self.client.get(url, {"reg_date": "2024-01-05"})
        pks = list(resp.context["cl"].queryset.values_list("pk", flat=True))
        self.assertCountEqual(pks, [self.att_2024_only.pk, self.att_both.pk])

    def test_attendee_export_get_preselects_year_and_preserves_action(self):
        url = reverse("admin:registeration_attendee_export") + "?program_year=2024"
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, 200)
        body = resp.content.decode("utf-8")
        self.assertIn('action=""', body)
        self.assertIn('name="filter_program_year"', body)
        self.assertIn('value="2024" selected', body)
        self.assertIn("Program Year", body)
        self.assertIn("export_selectable_fields.js", body)

    def test_attendee_export_post_with_changelist_year(self):
        url = reverse("admin:registeration_attendee_export") + "?program_year=2024"
        data = {
            "format": self.csv_format_idx,
            "resource": "0",
            "filter_program_year": "2024",
            "attendeeresource_surname": "on",
            "attendeeresource_other_name": "on",
            "attendeeresource_email": "on",
            "attendeeresource_phone": "on",
            "attendeeresource_cys_code": "on",
            "attendeeresource_church": "on",
            "attendeeresource_program_year": "on",
        }
        resp = self.client.post(url, data)
        self.assertEqual(resp.status_code, 200)
        rows = self._parse_csv(resp)
        self.assertCountEqual(
            [r["cys_code"] for r in rows], ["CYS2024-001", "CYSBOTH-001"]
        )
        for row in rows:
            self.assertEqual(row["Program Year"], "2024")
        self.assertIn("2024", resp["Content-Disposition"])

    def test_attendee_export_post_with_form_year_only(self):
        url = reverse("admin:registeration_attendee_export")
        data = {
            "format": self.csv_format_idx,
            "resource": "0",
            "filter_program_year": "2025",
            "attendeeresource_surname": "on",
            "attendeeresource_cys_code": "on",
            "attendeeresource_program_year": "on",
        }
        resp = self.client.post(url, data)
        self.assertEqual(resp.status_code, 200)
        rows = self._parse_csv(resp)
        self.assertCountEqual(
            [r["cys_code"] for r in rows], ["CYS2025-001", "CYSBOTH-001"]
        )
        for row in rows:
            self.assertEqual(row["Program Year"], "2025")

    def test_attendee_export_post_form_year_overrides_get_year(self):
        url = reverse("admin:registeration_attendee_export") + "?program_year=2024"
        data = {
            "format": self.csv_format_idx,
            "resource": "0",
            "filter_program_year": "2025",
            "attendeeresource_surname": "on",
            "attendeeresource_cys_code": "on",
            "attendeeresource_program_year": "on",
        }
        resp = self.client.post(url, data)
        self.assertEqual(resp.status_code, 200)
        rows = self._parse_csv(resp)
        self.assertCountEqual(
            [r["cys_code"] for r in rows], ["CYS2025-001", "CYSBOTH-001"]
        )
        for row in rows:
            self.assertEqual(row["Program Year"], "2025")

    def test_attendee_export_post_all_years_lists_multiple_years(self):
        url = reverse("admin:registeration_attendee_export")
        data = {
            "format": self.csv_format_idx,
            "resource": "0",
            "filter_program_year": "",
            "attendeeresource_surname": "on",
            "attendeeresource_cys_code": "on",
            "attendeeresource_program_year": "on",
        }
        resp = self.client.post(url, data)
        self.assertEqual(resp.status_code, 200)
        rows = self._parse_csv(resp)
        by_code = {r["cys_code"]: r["Program Year"] for r in rows}
        self.assertEqual(
            set(by_code.keys()), {"CYS2024-001", "CYS2025-001", "CYSBOTH-001"}
        )
        self.assertEqual(by_code["CYS2024-001"], "2024")
        self.assertEqual(by_code["CYS2025-001"], "2025")
        self.assertEqual(by_code["CYSBOTH-001"], "2024, 2025")

    def test_program_and_program_registration_filter_and_export(self):
        prog_cl = self.client.get(
            reverse("admin:program_program_changelist"), {"program_year": "2024"}
        )
        self.assertEqual(prog_cl.status_code, 200)
        self.assertCountEqual(
            list(prog_cl.context["cl"].queryset.values_list("pk", flat=True)),
            [self.prog_2024_a.pk, self.prog_2024_b.pk],
        )

        prog_export = self.client.post(
            reverse("admin:program_program_export"),
            {
                "format": self.csv_format_idx,
                "resource": "0",
                "filter_program_year": "2025",
                "programresource_name": "on",
                "programresource_program_year": "on",
            },
        )
        self.assertEqual(prog_export.status_code, 200)
        prog_rows = self._parse_csv(prog_export)
        self.assertEqual(len(prog_rows), 1)
        self.assertEqual(prog_rows[0]["name"], "Youth Summit 2025")
        self.assertEqual(prog_rows[0]["Program Year"], "2025")

        reg_cl = self.client.get(
            reverse("admin:program_programregistration_changelist"),
            {"program_year": "2025"},
        )
        self.assertEqual(reg_cl.status_code, 200)
        self.assertEqual(reg_cl.context["cl"].queryset.count(), 2)

        reg_export = self.client.post(
            reverse("admin:program_programregistration_export"),
            {
                "format": self.csv_format_idx,
                "resource": "0",
                "filter_program_year": "2025",
                "programregistrationresource_cys_code": "on",
                "programregistrationresource_program": "on",
                "programregistrationresource_program_year": "on",
            },
        )
        self.assertEqual(reg_export.status_code, 200)
        reg_rows = self._parse_csv(reg_export)
        self.assertCountEqual(
            [r["CYS Code"] for r in reg_rows], ["CYS2025-001", "CYSBOTH-001"]
        )
        for row in reg_rows:
            self.assertEqual(row["Program Year"], "2025")


class GetUserTagTests(TestCase):
    @staticmethod
    def _extract_pdf_text_bytes(pdf_bytes):
        import base64
        import re
        import zlib

        chunks = [pdf_bytes]
        for match in re.finditer(rb"stream\r?\n(.*?)\r?\n?endstream", pdf_bytes, re.DOTALL):
            raw = match.group(1).strip()
            try:
                chunks.append(zlib.decompress(base64.a85decode(raw, adobe=True)))
            except Exception:
                try:
                    chunks.append(zlib.decompress(raw))
                except Exception:
                    pass
        return b"\n".join(chunks)

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="CYS27-M10", password="pw")
        cls.attendee = Attendee.objects.create(
            attendee_user=cls.user,
            cys_code="CYS27-M10",
            surname="TER",
            other_name="Daniel",
            sex="M",
            state="Benue",
            lga_of_residence="Makurdi",
            town_of_residence="Wurukum",
            church="Mission House",
        )
        cls.prog_2027 = Program.objects.create(
            name="Christian Youth Summit Makurdi 2027",
            start_datetime=date(2027, 1, 6),
            end_datetime=date(2027, 1, 9),
            theme="Zealous for Good Works",
            scripture_reference="Titus 2:14",
        )
        cls.prog_custom = Program.objects.create(
            name="Youth Summit",
            start_datetime=date(2028, 1, 5),
            end_datetime=date(2028, 1, 8),
            theme="Arise and Shine (Isaiah 60:1)",
        )

    def test_get_user_tag_2027_returns_pdf_and_records_auth(self):
        from program.models import ProgramAuthentication

        resp = self.client.post(
            "/reg/get-user-tag",
            {"cys_code": "CYS27-M10", "program_id": str(self.prog_2027.id)},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        self.assertTrue(resp.content.startswith(b"%PDF-"))
        pdf_text = self._extract_pdf_text_bytes(resp.content)
        self.assertIn(b"ZEALOUS FOR GOOD WORKS", pdf_text)
        self.assertIn(b"TITUS 2:14", pdf_text)
        self.assertNotIn(b"Summit 2024", pdf_text)
        self.assertNotIn(b"FOR THE MASTER'S USE", pdf_text)
        self.assertTrue(
            ProgramAuthentication.objects.filter(
                attendee=self.attendee, program=self.prog_2027
            ).exists()
        )

    def test_get_user_tag_defaults_to_latest_program_when_program_id_omitted(self):
        resp = self.client.post(
            "/reg/get-user-tag",
            {"cys_code": "CYS27-M10"},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp["Content-Type"], "application/pdf")
        pdf_text = self._extract_pdf_text_bytes(resp.content)
        self.assertIn(b"Youth Summit 2028", pdf_text)
        self.assertIn(b"ARISE AND SHINE", pdf_text)
        self.assertIn(b"ISAIAH 60:1", pdf_text)

    def test_get_user_tag_invalid_cys_code_returns_400(self):
        resp = self.client.post(
            "/reg/get-user-tag",
            {"cys_code": "INVALID-CODE", "program_id": str(self.prog_2027.id)},
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)
