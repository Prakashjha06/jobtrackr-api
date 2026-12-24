"""Read operations for the tracker.

Every query is scoped to one user, and related data is fetched up front
(select_related / prefetch_related / annotate) so list endpoints run a fixed
number of queries however many rows they return.
"""

from django.db.models import Count, Prefetch, Q, QuerySet
from django.utils import timezone

from .models import Application, Company, Interview, StatusChange

Status = Application.Status


def company_queryset(user) -> QuerySet[Company]:
    return Company.objects.filter(owner=user).annotate(application_count=Count("applications"))


def application_queryset(user) -> QuerySet[Application]:
    return (
        Application.objects.filter(owner=user)
        .select_related("company")
        .annotate(interview_count=Count("interviews", distinct=True))
    )


def with_history(queryset: QuerySet[Application]) -> QuerySet[Application]:
    """Add the status history and interviews needed by the detail view."""
    return queryset.prefetch_related(
        Prefetch("status_changes", queryset=StatusChange.objects.order_by("changed_at", "id")),
        Prefetch("interviews", queryset=Interview.objects.order_by("scheduled_at")),
    )


def interview_queryset(user) -> QuerySet[Interview]:
    return Interview.objects.filter(application__owner=user).select_related("application__company")


def upcoming_interviews(user) -> QuerySet[Interview]:
    return interview_queryset(user).filter(
        scheduled_at__gte=timezone.now(), outcome=Interview.Outcome.PENDING
    )


def pipeline_stats(user) -> dict:
    """Count applications per status in a single query and work out the response rate.

    Response rate = applications that heard back (interview, offer or rejection)
    divided by applications actually sent (everything except the wishlist).
    """
    per_status = {status.value: Count("id", filter=Q(status=status.value)) for status in Status}
    counts = Application.objects.filter(owner=user).aggregate(total=Count("id"), **per_status)

    total = counts.pop("total")
    sent = total - counts[Status.WISHLIST]
    responded = counts[Status.INTERVIEWING] + counts[Status.OFFER] + counts[Status.REJECTED]
    response_rate = round(responded * 100 / sent, 1) if sent else 0.0

    return {
        "total": total,
        "by_status": counts,
        "sent": sent,
        "response_rate": response_rate,
    }
