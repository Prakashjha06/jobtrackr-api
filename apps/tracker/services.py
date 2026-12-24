"""Write operations for the tracker.

Business rules live here rather than in views or serializers, so they can be
reused (API, admin, management commands) and unit-tested without HTTP.
"""

from django.db import transaction
from django.utils import timezone

from .models import Application, StatusChange

Status = Application.Status

# Which statuses an application may move to from each status.
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    Status.WISHLIST: frozenset({Status.APPLIED, Status.WITHDRAWN}),
    Status.APPLIED: frozenset(
        {Status.INTERVIEWING, Status.OFFER, Status.REJECTED, Status.WITHDRAWN}
    ),
    Status.INTERVIEWING: frozenset({Status.OFFER, Status.REJECTED, Status.WITHDRAWN}),
    Status.OFFER: frozenset({Status.WITHDRAWN}),
    Status.REJECTED: frozenset(),
    Status.WITHDRAWN: frozenset(),
}

# A new application can only start at the top of the pipeline.
INITIAL_STATUSES: frozenset[str] = frozenset({Status.WISHLIST, Status.APPLIED})


class InvalidStatusTransition(Exception):
    def __init__(self, current: str, target: str):
        self.current = current
        self.target = target
        if current:
            message = f"Cannot move an application from '{current}' to '{target}'."
        else:
            message = f"A new application cannot start as '{target}'."
        super().__init__(message)


def can_transition(current: str, target: str) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, frozenset())


@transaction.atomic
def create_application(*, owner, status: str = Status.WISHLIST, **fields) -> Application:
    """Create an application and record its starting status in the history."""
    if status not in INITIAL_STATUSES:
        raise InvalidStatusTransition("", status)

    application = Application(owner=owner, status=status, **fields)
    if status == Status.APPLIED and application.applied_on is None:
        application.applied_on = timezone.localdate()
    application.save()

    StatusChange.objects.create(application=application, from_status="", to_status=status)
    return application


@transaction.atomic
def change_status(application: Application, new_status: str) -> Application:
    """Move an application along the pipeline and log the change.

    The row is re-read with a lock so two concurrent requests cannot both move
    it from the same starting status.
    """
    locked = Application.objects.select_for_update().get(pk=application.pk)
    if not can_transition(locked.status, new_status):
        raise InvalidStatusTransition(locked.status, new_status)

    previous = locked.status
    locked.status = new_status
    update_fields = ["status", "updated_at"]
    if new_status == Status.APPLIED and locked.applied_on is None:
        locked.applied_on = timezone.localdate()
        update_fields.append("applied_on")
    locked.save(update_fields=update_fields)

    StatusChange.objects.create(application=locked, from_status=previous, to_status=new_status)
    return locked
