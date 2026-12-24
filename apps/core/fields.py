from rest_framework import serializers


class OwnedPrimaryKeyRelatedField(serializers.PrimaryKeyRelatedField):
    """A primary-key field that only accepts objects owned by the requesting user.

    Without this, a user could attach their data to someone else's record just by
    guessing its id. Objects owned by other users are reported as "does not exist",
    so the API never reveals that they are there.
    """

    def __init__(self, owner_lookup: str = "owner", **kwargs):
        self.owner_lookup = owner_lookup
        super().__init__(**kwargs)

    def get_queryset(self):
        queryset = super().get_queryset()
        request = self.context.get("request")
        if request is None or not request.user.is_authenticated:
            return queryset.none()
        return queryset.filter(**{self.owner_lookup: request.user})
