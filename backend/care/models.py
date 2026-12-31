from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models


def positive(default):
    return models.PositiveIntegerField(default=default, validators=[MinValueValidator(1),
                                                                    MaxValueValidator(3650)])


class SchedulingPolicy(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, models.PROTECT, null=True)
    high_days = positive(3)
    medium_days = positive(7)
    low_days = positive(14)
    constituent_days = positive(7)
    response_days = positive(7)
    followup_days = positive(7)
    aging_percent = models.PositiveSmallIntegerField(default=20, validators=[MaxValueValidator(100)])
    review_minutes = positive(10)
    update_minutes = positive(5)
    followup_minutes = positive(10)


class Preference(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, models.CASCADE)
    insights = models.BooleanField(default=True)


class Acknowledgement(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, models.CASCADE)
    case = models.ForeignKey("cases.Case", models.PROTECT)
    key = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "case", "key"],
                                               name="unique_care_ack")]
