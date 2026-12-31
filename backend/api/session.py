from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .access import role


class Credentials(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(trim_whitespace=False, write_only=True)


@method_decorator(never_cache, name="dispatch")
@method_decorator(csrf_protect, name="dispatch")
class Session(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        user = request.user
        access = role(user)
        return Response({
            "lab": settings.CARE_LAB and access == "administrator",
            "role": access, "csrfToken": get_token(request),
            "name": (user.get_full_name() or user.get_username()) if access else "",
            "staff": getattr(getattr(user, "staffprofile", None), "pk", None) if access else None,
        })

    def post(self, request):
        credentials = Credentials(data=request.data)
        credentials.is_valid(raise_exception=True)
        user = authenticate(request=request, **credentials.validated_data)
        if not user or not role(user):
            return Response({"detail": "Sign-in failed."}, status=403)
        login(request, user)
        return self.get(request)

    def delete(self, request):
        logout(request)
        return Response(status=204)
