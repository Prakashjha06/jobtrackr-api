class UserScopedQuerysetMixin:
    """Build a view's queryset from the signed-in user.

    Subclasses set `model` and implement `get_user_queryset(user)`. Because every
    query is scoped to the user, another user's records are simply not found (404)
    rather than forbidden (403), which also avoids revealing that they exist.
    """

    model = None

    def get_queryset(self):
        # The OpenAPI generator calls get_queryset() without a real user.
        if getattr(self, "swagger_fake_view", False):
            return self.model.objects.none()
        return self.get_user_queryset(self.request.user)

    def get_user_queryset(self, user):
        raise NotImplementedError
