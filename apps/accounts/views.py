from drf_spectacular.utils import extend_schema
from rest_framework import generics, permissions, status
from rest_framework.authtoken.models import Token
from rest_framework.response import Response

from .serializers import AuthResponseSerializer, RegisterSerializer, UserSerializer


class RegisterView(generics.CreateAPIView):
    """Create an account and return an API token for it."""

    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    @extend_schema(responses={201: AuthResponseSerializer})
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        token, _ = Token.objects.get_or_create(user=user)
        payload = {"user": UserSerializer(user).data, "token": token.key}
        return Response(payload, status=status.HTTP_201_CREATED)


class MeView(generics.RetrieveAPIView):
    """Return the signed-in user."""

    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user
