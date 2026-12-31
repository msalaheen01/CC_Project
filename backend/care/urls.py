from django.urls import path
from .views import Ack, Plan, Policy, Preferences

urlpatterns = [
    path("daily/", Plan.as_view()),
    path("workload/", Plan.as_view(mode="workload")),
    path("cases/<int:pk>/", Plan.as_view(mode="case")),
    path("cases/<int:pk>/acknowledge/", Ack.as_view()),
    path("policy/", Policy.as_view()),
    path("preferences/", Preferences.as_view()),
]

