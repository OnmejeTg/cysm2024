import re

from rest_framework import serializers
from .models import Program, ProgramRegistration


class ProgramSerializer(serializers.ModelSerializer):
    flyer = serializers.FileField(required=False)
    description = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    scripture_reference = serializers.SerializerMethodField()

    class Meta:
        model = Program
        fields = "__all__"

    def get_scripture_reference(self, obj):
        raw_theme = (obj.theme or "").strip()
        if raw_theme:
            paren_match = re.match(r"^(.*?)\s*\(([^()]+)\)\s*$", raw_theme)
            if paren_match and any(ch.isdigit() for ch in paren_match.group(2)):
                return paren_match.group(2).strip()
            for sep in ("|", "—", "–", " - "):
                if sep in raw_theme:
                    left, right = raw_theme.rsplit(sep, 1)
                    if left.strip() and right.strip() and any(ch.isdigit() for ch in right):
                        return right.strip()
        year = obj.start_datetime.year if obj.start_datetime else None
        if year == 2027 and "ZEALOUS" in raw_theme.upper():
            return "Titus 2:14"
        return ""

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.flyer and instance.flyer.name:
            try:
                if not instance.flyer.storage.exists(instance.flyer.name):
                    data["flyer"] = None
            except Exception:
                data["flyer"] = None
        return data


class ProgramRegisterSerializer(serializers.Serializer):
    programe_id = serializers.CharField()
    user_cys_code = serializers.CharField()
    registrar_cys_code = serializers.CharField(required=False)


class GetAttendeeSerializer(serializers.ModelSerializer):

    class Meta:
        model = ProgramRegistration
        fields = "__all__"
        depth = 1
