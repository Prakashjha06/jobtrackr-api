import django_filters

from .models import Application, Interview


class ApplicationFilter(django_filters.FilterSet):
    applied_after = django_filters.DateFilter(field_name="applied_on", lookup_expr="gte")
    applied_before = django_filters.DateFilter(field_name="applied_on", lookup_expr="lte")

    class Meta:
        model = Application
        fields = ["status", "work_mode", "company"]


class InterviewFilter(django_filters.FilterSet):
    class Meta:
        model = Interview
        fields = ["application", "outcome"]
