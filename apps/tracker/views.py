from drf_spectacular.utils import extend_schema
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.core.views import UserScopedQuerysetMixin

from . import selectors, services
from .filters import ApplicationFilter, InterviewFilter
from .models import Application, Company, Interview
from .serializers import (
    ApplicationDetailSerializer,
    ApplicationSerializer,
    CompanySerializer,
    InterviewSerializer,
    PipelineStatsSerializer,
    StatusUpdateSerializer,
)


class CompanyViewSet(UserScopedQuerysetMixin, viewsets.ModelViewSet):
    model = Company
    serializer_class = CompanySerializer
    search_fields = ["name", "location"]
    ordering_fields = ["name", "created_at", "application_count"]
    ordering = ["name"]

    def get_user_queryset(self, user):
        return selectors.company_queryset(user)

    def perform_create(self, serializer):
        company = serializer.save(owner=self.request.user)
        company.application_count = 0


class ApplicationViewSet(UserScopedQuerysetMixin, viewsets.ModelViewSet):
    model = Application
    filterset_class = ApplicationFilter
    search_fields = ["role_title", "company__name", "notes"]
    ordering_fields = ["created_at", "applied_on", "status", "salary_max"]
    ordering = ["-created_at"]

    def get_user_queryset(self, user):
        queryset = selectors.application_queryset(user)
        if self.action == "retrieve":
            queryset = selectors.with_history(queryset)
        return queryset

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ApplicationDetailSerializer
        if self.action == "change_status":
            return StatusUpdateSerializer
        return ApplicationSerializer

    def perform_create(self, serializer):
        application = services.create_application(
            owner=self.request.user, **serializer.validated_data
        )
        # Re-read through the selector so the response has the same fields as a list item.
        serializer.instance = self.get_queryset().get(pk=application.pk)

    @extend_schema(request=StatusUpdateSerializer, responses=ApplicationDetailSerializer)
    @action(detail=True, methods=["post"], url_path="status")
    def change_status(self, request, pk=None):
        """Move the application to a new status; the move is checked and logged."""
        application = self.get_object()
        serializer = StatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            services.change_status(application, serializer.validated_data["status"])
        except services.InvalidStatusTransition as exc:
            raise ValidationError({"status": [str(exc)]}) from exc

        refreshed = selectors.with_history(self.get_queryset()).get(pk=application.pk)
        return Response(ApplicationDetailSerializer(refreshed, context={"request": request}).data)

    @extend_schema(responses=PipelineStatsSerializer)
    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Counts per status and the response rate for the signed-in user."""
        return Response(selectors.pipeline_stats(request.user))


class InterviewViewSet(UserScopedQuerysetMixin, viewsets.ModelViewSet):
    model = Interview
    serializer_class = InterviewSerializer
    filterset_class = InterviewFilter
    ordering_fields = ["scheduled_at", "created_at"]
    ordering = ["scheduled_at"]

    def get_user_queryset(self, user):
        return selectors.interview_queryset(user)

    @action(detail=False, methods=["get"])
    def upcoming(self, request):
        """Pending interviews from now on, soonest first."""
        queryset = self.filter_queryset(selectors.upcoming_interviews(request.user))
        page = self.paginate_queryset(queryset)
        serializer = self.get_serializer(page, many=True)
        return self.get_paginated_response(serializer.data)
