from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.csrf import csrf_failure as django_csrf_failure
from rest_framework.exceptions import ValidationError as APIError
from rest_framework.views import exception_handler


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "CSRF check failed. Refresh the session token."}, status=403)
    return django_csrf_failure(request, reason)


def handle_exception(exc, context):
    if isinstance(exc, ValidationError):
        exc = APIError(getattr(exc, "message_dict", None) or {"detail": exc.messages})
    return exception_handler(exc, context)
