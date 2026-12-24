from rest_framework import serializers

from apps.core.fields import OwnedPrimaryKeyRelatedField

from . import services
from .models import Application, Company, Interview, StatusChange


class CompanySerializer(serializers.ModelSerializer):
    application_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Company
        fields = ["id", "name", "website", "location", "application_count", "created_at"]
        read_only_fields = ["created_at"]

    def validate_name(self, value: str) -> str:
        value = value.strip()
        user = self.context["request"].user
        duplicates = Company.objects.filter(owner=user, name__iexact=value)
        if self.instance is not None:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise serializers.ValidationError("You already have a company with this name.")
        return value


class StatusChangeSerializer(serializers.ModelSerializer):
    class Meta:
        model = StatusChange
        fields = ["from_status", "to_status", "changed_at"]


class InterviewSerializer(serializers.ModelSerializer):
    application = OwnedPrimaryKeyRelatedField(queryset=Application.objects.all())
    role_title = serializers.CharField(source="application.role_title", read_only=True)
    company_name = serializers.CharField(source="application.company.name", read_only=True)

    class Meta:
        model = Interview
        fields = [
            "id",
            "application",
            "role_title",
            "company_name",
            "round_name",
            "scheduled_at",
            "outcome",
            "notes",
        ]


class ApplicationSerializer(serializers.ModelSerializer):
    company = OwnedPrimaryKeyRelatedField(queryset=Company.objects.all())
    company_name = serializers.CharField(source="company.name", read_only=True)
    status = serializers.ChoiceField(choices=Application.Status.choices, required=False)
    interview_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Application
        fields = [
            "id",
            "company",
            "company_name",
            "role_title",
            "job_url",
            "work_mode",
            "status",
            "applied_on",
            "salary_min",
            "salary_max",
            "notes",
            "interview_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def validate_status(self, value: str) -> str:
        if self.instance is not None:
            if value != self.instance.status:
                raise serializers.ValidationError(
                    "Change status with POST /api/applications/{id}/status/ "
                    "so the move is checked and recorded."
                )
        elif value not in services.INITIAL_STATUSES:
            raise serializers.ValidationError(
                "A new application must start as 'wishlist' or 'applied'."
            )
        return value

    def validate(self, attrs):
        salary_min = attrs.get("salary_min", getattr(self.instance, "salary_min", None))
        salary_max = attrs.get("salary_max", getattr(self.instance, "salary_max", None))
        if salary_min is not None and salary_max is not None and salary_min > salary_max:
            raise serializers.ValidationError(
                {"salary_max": "Must be greater than or equal to salary_min."}
            )
        return attrs


class ApplicationDetailSerializer(ApplicationSerializer):
    status_changes = StatusChangeSerializer(many=True, read_only=True)
    interviews = InterviewSerializer(many=True, read_only=True)
    allowed_next_statuses = serializers.SerializerMethodField()

    class Meta(ApplicationSerializer.Meta):
        fields = ApplicationSerializer.Meta.fields + [
            "allowed_next_statuses",
            "status_changes",
            "interviews",
        ]

    def get_allowed_next_statuses(self, obj: Application) -> list[str]:
        return sorted(services.ALLOWED_TRANSITIONS.get(obj.status, frozenset()))


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Application.Status.choices)


class PipelineStatsSerializer(serializers.Serializer):
    """Shape of the stats response; used for API docs."""

    total = serializers.IntegerField()
    by_status = serializers.DictField(child=serializers.IntegerField())
    sent = serializers.IntegerField()
    response_rate = serializers.FloatField(
        help_text="Percent of sent applications that got a reply."
    )
