import hashlib
import hmac
import time
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from .models import FuelReport


class FuelReportTests(TestCase):
    def setUp(self):
        self.now = int(time.time())
        clock = patch('temps.views.time')
        clock.start().time.return_value = self.now
        self.addCleanup(clock.stop)
        config = patch('temps.views.AutoConfig', return_value=lambda key: 'test-secret')
        config.start()
        self.addCleanup(config.stop)

    def post_report(self, pulse_count, age=0, source='dryer-1', signature=None):
        timestamp = self.now - age
        payload = f'fuel:{pulse_count}:{source}:{timestamp}'.encode()
        return self.client.post(reverse('fuel_api'), {
            'source': source,
            'timestamp': timestamp,
            'pulse_count': pulse_count,
            'hash': signature or hmac.new(b'test-secret', payload, hashlib.sha256).hexdigest(),
        })

    def chart_data(self, minutes):
        return self.client.get(reverse('line_chart_json'), {'minutes': minutes}).json()

    def test_latest_pair_uses_report_time_and_ignores_retries(self):
        for count, age in [(2000, 0), (1600, 60), (1200, 90), (2000, 0)]:
            self.assertEqual(self.post_report(count, age).status_code, 200)

        self.assertEqual(FuelReport.objects.count(), 3)
        data = self.chart_data(30)
        self.assertEqual(data['datasets'], [])
        self.assertEqual(data['fuel_consumption_l_per_hour'], {'dryer-1': 30.0})

    def test_window_source_and_future_readings(self):
        FuelReport.objects.bulk_create([
            FuelReport(source='dryer-1', timestamp=self.now - 2400, pulse_count=1000),
            FuelReport(source='dryer-1', timestamp=self.now - 60, pulse_count=1520),
            FuelReport(source='dryer-1', timestamp=self.now + 60, pulse_count=1600),
            FuelReport(source='dryer-2', timestamp=self.now - 90, pulse_count=10000),
        ])

        self.assertNotIn('fuel_consumption_l_per_hour', self.chart_data(30))
        self.assertEqual(self.chart_data(60)['fuel_consumption_l_per_hour'], {'dryer-1': 1.0})

    def test_counter_reset_and_idle_rate(self):
        for count, age, source in [(900, 60, 'reset'), (3, 0, 'reset'),
                                   (42, 60, 'idle'), (42, 0, 'idle')]:
            self.assertEqual(self.post_report(count, age, source).status_code, 200)

        self.assertEqual(self.chart_data(30)['fuel_consumption_l_per_hour'], {'idle': 0.0})

    def test_report_validates_count_and_signature(self):
        for invalid in (-1, '0.5', 2**63):
            with self.subTest(pulse_count=invalid):
                self.assertEqual(self.post_report(invalid).status_code, 400)
        self.assertEqual(self.post_report(0, signature='invalid').status_code, 403)
        self.assertEqual(self.post_report(0, age=121).status_code, 403)
        self.assertFalse(FuelReport.objects.exists())
        self.assertEqual(self.post_report(0).status_code, 200)
