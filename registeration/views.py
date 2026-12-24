from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from program.models import Program, ProgramAuthentication, ProgramRegistration
from .serializers import (
    AttendeeSerializer,
    CreateRegistrarSerializer,
    LoginSerializer,
    RegistrarSerializer,
    TagSerializer,
    UpdateAttendeeSerializer,
)
from .models import Attendee, Registrar
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.contrib.auth.models import User
from django.contrib.auth.hashers import check_password
from rest_framework_simplejwt.tokens import RefreshToken
from django.http import HttpResponse
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.units import inch
from reportlab.lib.pagesizes import portrait
from reportlab.lib import colors
from django.conf import settings
import os

import logging
import traceback
from django.db import transaction

logger = logging.getLogger(__name__)

class Registration(generics.GenericAPIView):
    serializer_class = AttendeeSerializer
    queryset = Attendee.objects.all()

    def post(self, request):
        try:
            with transaction.atomic():
                serializer = self.serializer_class(data=request.data)
                if not serializer.is_valid():
                    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
                
                serializer.save()

            program_id = request.data.get('program')
            user_cys_code = serializer.data.get("cys_code")
            registrar_cys_code = request.data.get('registrar_cys_code')

            if program_id:
                try:
                    program = Program.objects.get(id=program_id)
                    attendee = Attendee.objects.get(cys_code=user_cys_code)
                    
                    program_reg, created = ProgramRegistration.objects.get_or_create(
                        attendee=attendee, program=program
                    )
                    
                    if registrar_cys_code:
                        try:
                            registrar = Registrar.objects.get(reg_id=registrar_cys_code)
                            program_reg.registered_by = registrar
                            program_reg.save()
                        except (Registrar.DoesNotExist, Exception):
                            pass
                except (Program.DoesNotExist, Attendee.DoesNotExist, Exception) as e:
                    logger.error(f"Program association failed: {str(e)}")

            return Response(
                {"status": "success", "data": serializer.data},
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            logger.error(f"Registration Error: {str(e)}")
            logger.error(traceback.format_exc())
            return Response(
                {"status": "error", "message": str(e)}, 
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class ViewAttendance(generics.ListAPIView):
    serializer_class = AttendeeSerializer
    queryset = Attendee.objects.all()
    filter_backends = (DjangoFilterBackend,)
    search_fields = [
        "id",
        "surname",
        "sex",
        "state",
        "occupation",
        "town_of_residence",
        "lga_of_residence",
        "school",
        "marital_status",
    ]
    filterset_fields = search_fields


class ViewAttendee(generics.GenericAPIView):
    serializer_class = AttendeeSerializer
    queryset = Attendee.objects.all()

    def get(self, request, pk):
        attendee = get_object_or_404(Attendee, pk=pk)
        serializer_data = self.serializer_class(attendee).data
        if Registrar.objects.filter(attendee=attendee).exists():
            serializer_data['is_registrar'] = True
        else:
            serializer_data['is_registrar'] = False

        return Response({"data":serializer_data}, status=status.HTTP_200_OK)




class AttendeeUpdate(generics.UpdateAPIView):
    serializer_class = UpdateAttendeeSerializer
    queryset = Attendee.objects.all()


class Login(generics.GenericAPIView):
    serializer_class = LoginSerializer

    def post(self, request):
        password = request.data["password"]
        username = request.data["username"]

        auth_user = User.objects.filter(username=username).first()
        if not auth_user or not check_password(password, auth_user.password):
            response_data = {
                "status": "error",
                "message": "Invalid credentials",
            }
            return Response(response_data, status=status.HTTP_401_UNAUTHORIZED)

        user_type = None
        try:
            attendee_user = Attendee.objects.filter(cys_code=username)[0]
        except:
            attendee_user = None
        # staff_user = Staff.objects.filter(staff_id=username).first()

        if attendee_user:
            user_type = "admin"
        # elif staff_user:
        #     designation = staff_user.designation.lower()
        #     if designation in ["admin", "form master", "bursar"]:
        #         user_type = designation
        #     else:
        #         user_type = "invalid"

        if user_type is None:
            response_data = {
                "status": "error",
                "message": "User type not found",
            }
            return Response(response_data, status=status.HTTP_404_NOT_FOUND)

        refresh = RefreshToken.for_user(auth_user)
        response_data = {
            "status": "success",
            "refresh": str(refresh),
            "access": str(refresh.access_token),
            "user_type": user_type,
            "user_id": attendee_user.id,
        }
        return Response(response_data)


class GetUserTag(generics.GenericAPIView):
    serializer_class = TagSerializer
    permission_classes = []

    DEFAULT_YEAR = 2027
    DEFAULT_THEME = "ZEALOUS FOR GOOD WORKS"
    DEFAULT_REFERENCE = "TITUS 2:14"

    @staticmethod
    def _split_theme_and_reference(raw_theme, raw_ref):
        import re

        theme_text = (raw_theme or "").strip()
        ref_text = (raw_ref or "").strip()

        if theme_text and not ref_text:
            paren_match = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", theme_text)
            if paren_match and any(ch.isdigit() for ch in paren_match.group(2)):
                theme_text = paren_match.group(1).strip()
                ref_text = paren_match.group(2).strip()
            else:
                for sep in ("|", "—", "–", " - "):
                    if sep in theme_text:
                        left, right = theme_text.rsplit(sep, 1)
                        if left.strip() and right.strip() and any(ch.isdigit() for ch in right):
                            theme_text = left.strip()
                            ref_text = right.strip()
                            break

        return theme_text, ref_text

    @staticmethod
    def _fit_font_size(canvas, text, font_name, max_size, min_size, max_width):
        size = max_size
        while size > min_size and canvas.stringWidth(text, font_name, size) > max_width:
            size -= 0.5
        return size

    @staticmethod
    def _wrap_text(canvas, text, font_name, font_size, max_width, max_lines=2):
        words = text.split()
        if not words:
            return []
        lines = []
        current = words[0]
        for word in words[1:]:
            candidate = f"{current} {word}"
            if canvas.stringWidth(candidate, font_name, font_size) <= max_width:
                current = candidate
            else:
                lines.append(current)
                current = word
                if len(lines) == max_lines - 1:
                    break
        consumed = len(" ".join(lines).split()) if lines else 0
        remainder = " ".join(words[consumed:]) if consumed < len(words) else ""
        if remainder:
            lines.append(remainder)
        return lines[:max_lines]

    def generate_pdf(self, response, content_width, content_height, attendee, program=None):
        page_w = 4.13 * inch
        page_h = 5.83 * inch
        c = Canvas(response, pagesize=portrait((page_w, page_h)))

        left_margin = 0.2 * inch
        bottom_margin = 0.2 * inch
        center_x = page_w / 2
        inner_w = content_width - 0.36 * inch

        purple = colors.HexColor("#6a0d6e")
        purple_deep = colors.HexColor("#4a0854")
        crimson = colors.HexColor("#be202f")
        gold = colors.HexColor("#f5c518")
        ink = colors.HexColor("#1f182e")
        muted = colors.HexColor("#5b5270")
        tint = colors.HexColor("#f6ecfa")

        # Determine dynamic program metadata
        program_year = (
            program.start_datetime.year
            if program and program.start_datetime
            else self.DEFAULT_YEAR
        )
        raw_name = (program.name or "").strip() if program else ""
        if raw_name:
            program_title = (
                raw_name if str(program_year) in raw_name else f"{raw_name} {program_year}"
            )
        else:
            program_title = f"Summit {program_year}"

        raw_theme = (program.theme or "").strip() if program else ""
        raw_ref = (getattr(program, "scripture_reference", None) or "").strip() if program else ""
        if not raw_theme:
            theme_text = self.DEFAULT_THEME
            reference_text = raw_ref or self.DEFAULT_REFERENCE
        else:
            theme_text, reference_text = self._split_theme_and_reference(raw_theme, raw_ref)
            if not reference_text and program_year == self.DEFAULT_YEAR and "ZEALOUS" in theme_text.upper():
                reference_text = self.DEFAULT_REFERENCE

        theme_text = theme_text.upper()
        reference_text = reference_text.upper()

        # Subtle card background & royal purple border
        c.setFillColor(colors.white)
        c.setStrokeColor(purple)
        c.setLineWidth(2)
        c.roundRect(left_margin, bottom_margin, content_width, content_height, 8, stroke=1, fill=1)

        # Top purple header accent bar
        bar_h = 0.22 * inch
        c.setFillColor(purple)
        c.rect(left_margin, bottom_margin + content_height - bar_h, content_width, bar_h, stroke=0, fill=1)
        c.setFillColor(gold)
        c.rect(left_margin, bottom_margin + content_height - bar_h - 0.04 * inch, content_width, 0.04 * inch, stroke=0, fill=1)

        # Logo with graceful fallback
        logo_candidates = [
            os.path.join(settings.MEDIA_ROOT, "logo-copy.png"),
            os.path.join(settings.BASE_DIR, "logo-copy.png"),
        ]
        image_path = next((p for p in logo_candidates if os.path.exists(p)), None)
        if image_path:
            logo_size = 0.92 * inch
            c.drawImage(
                image_path,
                center_x - logo_size / 2,
                4.38 * inch,
                width=logo_size,
                height=logo_size,
                preserveAspectRatio=True,
                mask="auto",
            )

        # Organization title & tagline
        c.setFillColor(purple_deep)
        c.setFont("Helvetica-Bold", 13.5)
        c.drawCentredString(center_x, 4.14 * inch, "Christian Youth Summit Makurdi")
        c.setFillColor(muted)
        c.setFont("Helvetica-Oblique", 9.5)
        c.drawCentredString(center_x, 3.96 * inch, "...in pursuit of revival")

        # Dynamic program title
        title_size = self._fit_font_size(c, program_title, "Helvetica-Bold", 18, 11.5, inner_w)
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", title_size)
        c.drawCentredString(center_x, 3.58 * inch, program_title)

        # Crimson theme banner
        banner_x = left_margin + 0.16 * inch
        banner_w = content_width - 0.32 * inch
        banner_h = 0.62 * inch
        banner_y = 2.76 * inch
        c.setFillColor(crimson)
        c.roundRect(banner_x, banner_y, banner_w, banner_h, 5, stroke=0, fill=1)

        theme_line_text = f"THEME: {theme_text}"
        theme_font_size = self._fit_font_size(c, theme_line_text, "Helvetica-Bold", 9.5, 7.5, banner_w - 0.2 * inch)
        theme_lines = self._wrap_text(c, theme_line_text, "Helvetica-Bold", theme_font_size, banner_w - 0.2 * inch, max_lines=2)

        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", theme_font_size)
        if len(theme_lines) == 1:
            top_y = banner_y + (0.37 * inch if reference_text else 0.26 * inch)
            c.drawCentredString(center_x, top_y, theme_lines[0])
            if reference_text:
                c.setFillColor(gold)
                c.setFont("Helvetica-Bold", 8.5)
                c.drawCentredString(center_x, banner_y + 0.14 * inch, reference_text)
        else:
            c.drawCentredString(center_x, banner_y + 0.43 * inch, theme_lines[0])
            c.drawCentredString(center_x, banner_y + 0.28 * inch, theme_lines[1])
            if reference_text:
                c.setFillColor(gold)
                c.setFont("Helvetica-Bold", 8)
                c.drawCentredString(center_x, banner_y + 0.1 * inch, reference_text)

        # Attendee information
        full_name = f"{attendee.surname} {attendee.other_name}".strip().upper()
        sex_label = (attendee.sex or "").strip().capitalize()
        if sex_label == "M":
            sex_label = "Male"
        elif sex_label == "F":
            sex_label = "Female"

        label_x = left_margin + 0.28 * inch
        value_x = left_margin + 1.18 * inch
        value_max_w = left_margin + content_width - value_x - 0.2 * inch

        c.setFillColor(muted)
        c.setFont("Helvetica", 9.5)
        c.drawString(label_x, 2.34 * inch, "Full Name:")
        name_font = self._fit_font_size(c, full_name, "Helvetica-Bold", 12, 8.5, value_max_w)
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", name_font)
        c.drawString(value_x, 2.34 * inch, full_name)

        c.setStrokeColor(tint)
        c.setLineWidth(1)
        c.line(label_x, 2.18 * inch, left_margin + content_width - 0.28 * inch, 2.18 * inch)

        c.setFillColor(muted)
        c.setFont("Helvetica", 9.5)
        c.drawString(label_x, 1.92 * inch, "Sex:")
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", 11.5)
        c.drawString(value_x, 1.92 * inch, sex_label or "—")

        c.line(label_x, 1.76 * inch, left_margin + content_width - 0.28 * inch, 1.76 * inch)

        c.setFillColor(muted)
        c.setFont("Helvetica", 9.5)
        c.drawString(label_x, 1.5 * inch, "Bible Study:")
        c.setStrokeColor(muted)
        c.setLineWidth(0.8)
        c.line(value_x, 1.48 * inch, left_margin + content_width - 0.3 * inch, 1.48 * inch)

        # CYS ID Pill Badge
        pill_w = 2.65 * inch
        pill_h = 0.44 * inch
        pill_x = center_x - pill_w / 2
        pill_y = 0.78 * inch
        c.setFillColor(tint)
        c.setStrokeColor(purple)
        c.setLineWidth(1.2)
        c.roundRect(pill_x, pill_y, pill_w, pill_h, 6, stroke=1, fill=1)

        tag_label_w = 0.85 * inch
        c.setFillColor(purple)
        c.roundRect(pill_x, pill_y, tag_label_w, pill_h, 6, stroke=0, fill=1)
        c.rect(pill_x + tag_label_w - 6, pill_y, 6, pill_h, stroke=0, fill=1)

        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 10.5)
        c.drawCentredString(pill_x + tag_label_w / 2, pill_y + 0.16 * inch, "CYS ID")

        cys_id = (attendee.cys_code or "").strip()
        id_font = self._fit_font_size(c, cys_id, "Helvetica-Bold", 12.5, 9, pill_w - tag_label_w - 0.16 * inch)
        c.setFillColor(ink)
        c.setFont("Helvetica-Bold", id_font)
        c.drawCentredString(pill_x + tag_label_w + (pill_w - tag_label_w) / 2, pill_y + 0.15 * inch, cys_id)

        # Program date range footer
        if program and program.start_datetime and program.end_datetime:
            date_str = f"{program.start_datetime.strftime('%d %b')} - {program.end_datetime.strftime('%d %b %Y')}"
            c.setFillColor(muted)
            c.setFont("Helvetica", 8.5)
            c.drawCentredString(center_x, 0.46 * inch, date_str)
        elif program and program.start_datetime:
            c.setFillColor(muted)
            c.setFont("Helvetica", 8.5)
            c.drawCentredString(center_x, 0.46 * inch, program.start_datetime.strftime("%d %b %Y"))

        c.save()

    def post(self, request):
        cys_code = (self.request.data.get("cys_code") or "").strip()
        program_id = self.request.data.get("program_id")

        if not cys_code:
            return Response(
                {"error": "cys_code is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            attendee = Attendee.objects.get(cys_code=cys_code)
        except Attendee.DoesNotExist:
            return Response(
                {"error": "Invalid cys code or program id"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if program_id in (None, ""):
            program = Program.objects.order_by("-start_datetime").first()
            if not program:
                return Response(
                    {"error": "No program available for tag generation"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        else:
            try:
                program = Program.objects.get(id=program_id)
            except (Program.DoesNotExist, ValueError, TypeError):
                return Response(
                    {"error": "Invalid cys code or program id"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        output_filename = f"{attendee.cys_code}.pdf"
        response = HttpResponse(content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{output_filename}"'
        content_width = 3.73 * inch
        content_height = 5.43 * inch
        self.generate_pdf(response, content_width, content_height, attendee, program=program)

        if not ProgramAuthentication.objects.filter(program=program, attendee=attendee).exists():
            ProgramAuthentication.objects.create(program=program, attendee=attendee)

        return response

class ListRegistrar(generics.ListAPIView):
    serializer_class = RegistrarSerializer
    queryset = Registrar.objects.all()


class CreateRegistrar(generics.GenericAPIView):
    serializer_class = CreateRegistrarSerializer

    def post(self, request):
        cys_code = self.request.data.get("cys_code")

        try:
            attendee = Attendee.objects.get(cys_code=cys_code)
        except Attendee.DoesNotExist:
            return Response(
                {"Error": "Invalid csy_code"}, status=status.HTTP_404_NOT_FOUND
            )

        registrar_exists = Registrar.objects.filter(attendee=attendee).exists()
        if registrar_exists:
            return Response(
                {"Error": "Registrar already exists for this attendee"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            last_entry = Registrar.objects.latest("reg_id")
            last_entry_count = int(last_entry.reg_id.split("-")[-1]) + 1
        except Registrar.DoesNotExist:
            last_entry_count = 1

        formatted_id = "%03d" % last_entry_count
        reg_id = f"REG-{formatted_id}"

        Registrar.objects.create(attendee=attendee, reg_id=reg_id)

        return Response(
            {"Success": "Registrar created successfully"},
            status=status.HTTP_201_CREATED,
        )
