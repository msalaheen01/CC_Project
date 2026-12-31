from django.db import models


class Experiment(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    config = models.JSONField()
    artifact = models.BinaryField()

