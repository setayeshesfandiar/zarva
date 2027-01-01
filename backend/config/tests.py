from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.shops.models import Shop


class GlobalExceptionEnvelopeTests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name="Exception envelope shop")
        self.owner = User.objects.create_user(
            username="exception_envelope_owner",
            password="StrongTestPassword!2027",
            full_name="Owner",
            shop=self.shop,
            role="OWNER",
        )
        self.client.force_authenticate(self.owner)

    def test_serializer_validation_error_uses_standard_envelope(self):
        response = self.client.post(
            "/api/v1/bank-cards/",
            {
                "bank_name": "Test Bank",
                "cardholder_name": "Owner",
                "card_number": "6037991234567891",
                "is_default": False,
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["error"]["code"], "VALIDATION_ERROR")
        self.assertIn("card_number", response.data["error"]["details"])

    def test_not_found_error_uses_standard_envelope(self):
        response = self.client.get("/api/v1/payments/999999/")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(response.data["error"]["code"], "NOT_FOUND")
        self.assertIn("message", response.data["error"])
        self.assertIn("details", response.data["error"])
