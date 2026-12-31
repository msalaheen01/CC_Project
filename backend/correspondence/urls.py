from django.urls import path

from .views import Mail
from .followups import Followups

urlpatterns = [
    path("followups/", Followups.as_view()),
    path("followups/<int:pk>/", Followups.as_view()),
    path("", Mail.as_view()),
    path("<int:pk>/", Mail.as_view()),
    *[path(f"<int:pk>/{action}/", Mail.as_view(), {"action": action})
      for action in ("read", "link", "reply")],
]
