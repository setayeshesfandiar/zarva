
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APITestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.shops.models import Shop
from .models import DailyClosing


class ClosingAndReportsAPITests(APITestCase):
    def setUp(self):
        self.shop = Shop.objects.create(name='فروشگاه بستن روز')
        self.user = User.objects.create_user(
            username='closing_api_test', password='TestPass123!',
            full_name='مالک', shop=self.shop,
        )
        self.client.force_authenticate(user=self.user)

    def test_close_day_and_prevent_duplicate_close(self):
        first = self.client.post('/api/v1/day-closing/', {}, format='json')
        second = self.client.post('/api/v1/day-closing/', {}, format='json')
        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(DailyClosing.objects.filter(shop=self.shop).count(), 1)

    def test_reopen_day(self):
        self.client.post('/api/v1/day-closing/', {}, format='json')
        response = self.client.post('/api/v1/day-closing/reopen/', {'reason': 'اصلاح فاکتور'}, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        closing = DailyClosing.objects.get(shop=self.shop)
        self.assertEqual(closing.reopen_reason, 'اصلاح فاکتور')
        status_response = self.client.get('/api/v1/day-closing/')
        self.assertEqual(status_response.data['data']['closing']['reopen_reason'], 'اصلاح فاکتور')

    def test_reopen_day_requires_reason(self):
        self.client.post('/api/v1/day-closing/', {}, format='json')
        response = self.client.post('/api/v1/day-closing/reopen/', {}, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(DailyClosing.objects.get(shop=self.shop).is_closed)

    def test_non_owner_cannot_close_or_reopen_day(self):
        self.user.role = 'STAFF'
        self.user.save(update_fields=['role'])
        close_response = self.client.post('/api/v1/day-closing/', {}, format='json')
        reopen_response = self.client.post('/api/v1/day-closing/reopen/', {}, format='json')
        self.assertEqual(close_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(reopen_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(DailyClosing.objects.filter(shop=self.shop).exists())

    def test_reports_endpoint(self):
        response = self.client.get('/api/v1/reports/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('sales', response.data['data'])
        self.assertIn('payments', response.data['data'])
        self.assertIn('inventory_movements', response.data['data'])
        self.assertIn('weight_delta_grams', response.data['data']['inventory_movements'])
        self.assertIn('closed_dates', response.data['data'])

    def test_reports_only_list_closings_that_remain_closed(self):
        today = timezone.localdate()
        closing = DailyClosing.objects.create(
            shop=self.shop,
            closing_date=today,
            summary={},
            closed_by=self.user,
        )

        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['closed_dates'], [today.isoformat()])

        closing.reopened_at = timezone.now()
        closing.save(update_fields=['reopened_at'])
        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['closed_dates'], [])

    def test_daily_closing_status_does_not_expose_another_shop(self):
        other_shop = Shop.objects.create(name='فروشگاه دیگر')
        other_owner = User.objects.create_user(
            username='other_closing_owner',
            password='TestPass123!',
            full_name='مالک دوم',
            shop=other_shop,
        )
        DailyClosing.objects.create(
            shop=other_shop,
            closing_date=timezone.localdate(),
            summary={'secret': 'other shop data'},
            closed_by=other_owner,
        )

        response = self.client.get('/api/v1/day-closing/')

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['data']['is_closed'])
        self.assertIsNone(response.data['data']['closing'])

    def test_reports_do_not_expose_another_shop_closed_dates(self):
        other_shop = Shop.objects.create(name='فروشگاه گزارش دیگر')
        other_owner = User.objects.create_user(
            username='other_reports_owner',
            password='TestPass123!',
            full_name='مالک گزارش دوم',
            shop=other_shop,
        )
        today = timezone.localdate()
        DailyClosing.objects.create(
            shop=other_shop,
            closing_date=today,
            summary={'secret': 'other shop data'},
            closed_by=other_owner,
        )

        response = self.client.get(
            f'/api/v1/reports/?date_from={today.isoformat()}&date_to={today.isoformat()}'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['data']['closed_dates'], [])
