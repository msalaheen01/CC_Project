from django.test import TestCase
from django.urls import reverse


class HealthTests(TestCase):
    def test_health(self):
        response = self.client.get(reverse("health"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_read_only(self):
        self.assertEqual(self.client.post(reverse("health")).status_code, 405)
