import hashlib
import hmac
import time
from datetime import datetime, timedelta
from unittest.mock import patch

from django.db import IntegrityError, transaction
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import DryingEvent, FuelReport, Temperature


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


@override_settings(DRYER_AMBIENT_SENSOR_SOURCE='outside')
class DryingEventTests(TestCase):
    def setUp(self):
        self.start = {
            'dryer_source': 'dryer-1',
            'grain': 'Barley',
            'start_time': '2026-09-10T08:15:30',
            'grain_moisture_start': 20.1,
        }
        self.list_url = reverse('drying_event_list')
        self.api_url = reverse('drying_events_api')
        start = datetime.fromisoformat(self.start['start_time'])
        Temperature.objects.bulk_create([
            Temperature(source='outside', time=start - timedelta(minutes=5), temp=0, humidity=65),
            Temperature(source='outside', time=start + timedelta(seconds=1), temp=6, humidity=66),
            Temperature(source='dryer-1', time=start, temp=50, humidity=30),
            Temperature(source='outside', time=datetime(2026, 9, 10, 11, 29, 30), temp=12.5, humidity=65),
        ])

    def test_create_and_finish_event_in_html(self):
        self.assertContains(self.client.get(reverse('index')), self.list_url)
        self.assertContains(self.client.get(self.list_url), 'No drying events yet.')
        response = self.client.post(reverse('drying_event_create'), self.start)
        self.assertRedirects(response, self.list_url)
        event = DryingEvent.objects.get()
        self.assertIsNone(event.end_time)
        self.assertContains(self.client.get(self.list_url), 'In progress')

        edit_url = reverse('drying_event_edit', args=[event.pk])
        self.assertContains(self.client.get(edit_url), 'value="2026-09-10T08:15:30"')
        response = self.client.post(edit_url, {
            **self.start, 'end_time': '2026-09-10T11:30:30',
            'grain_moisture_end': '13,5', 'notes': 'Moved to storage',
        }, HTTP_ACCEPT_LANGUAGE='fi')
        self.assertRedirects(response, self.list_url)
        event.refresh_from_db()
        self.assertEqual(event.ambient_temp_end, 12.5)
        self.assertEqual(event.grain_moisture_end, 13.5)
        response = self.client.get(self.list_url)
        self.assertContains(response, '0 °C')
        self.assertContains(response, '12.50 °C')
        self.assertContains(response, '3\u00a0hours, 15\u00a0minutes')
        self.assertContains(response, 'Moved to storage')
        self.assertNotContains(response, 'In progress')

    def test_api_create_read_update_with_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(self.api_url, self.start, content_type='application/json').status_code, 403)
        client.get(self.api_url)
        csrf_header = {'HTTP_X_CSRFTOKEN': client.cookies['csrftoken'].value}
        response = client.post(self.api_url, self.start, content_type='application/json', **csrf_header)
        self.assertEqual(response.status_code, 201)
        detail_url = response['Location']
        created = response.json()
        self.assertEqual(created['ambient_temp_start'], 0)
        self.assertEqual(created['ambient_sensor_source'], 'outside')
        self.assertIsNone(created['duration_seconds'])
        self.assertEqual(client.get(detail_url).json(), created)
        self.assertEqual(client.get(self.api_url).json()['results'], [created])

        data = {**self.start, 'end_time': '2026-09-10T10:15:30', 'grain_moisture_end': 12.5}
        response = client.put(
            detail_url, data, content_type='application/json', HTTP_ACCEPT_LANGUAGE='fi', **csrf_header,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['duration_seconds'], 7200)
        self.assertEqual(response.json()['grain_moisture_end'], 12.5)
        self.assertIsNone(response.json()['ambient_temp_end'])
        self.assertEqual(DryingEvent.objects.count(), 1)
        self.assertEqual(client.get(reverse('drying_event_api', args=[999])).status_code, 404)

    def test_api_rejects_invalid_times_and_measurements(self):
        for data, field in [
            ({'end_time': self.start['start_time']}, 'end_time'),
            ({'grain_moisture_end': 5}, 'end_time'),
            ({'grain_moisture_start': 10**400}, 'grain_moisture_start'),
            ({'grain_moisture_start': 101}, 'grain_moisture_start'),
            ({'start_time': '2026-09-10T08:15:30Z'}, 'start_time'),
        ]:
            with self.subTest(data=data):
                response = self.client.post(self.api_url, {**self.start, **data}, content_type='application/json')
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json()['errors'])
        self.assertFalse(DryingEvent.objects.exists())

    def test_ambient_reading_uses_selected_source_and_updates_when_time_changes(self):
        data = {**self.start, 'ambient_sensor_source': 'another-outside'}
        start = datetime.fromisoformat(self.start['start_time'])
        Temperature.objects.create(
            source='another-outside', time=start, temp=8, humidity=73,
        )
        response = self.client.post(self.api_url, data, content_type='application/json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()['ambient_temp_start'], 8)
        detail_url = response['Location']
        Temperature.objects.filter(source='another-outside').delete()
        response = self.client.put(detail_url, {**data, 'notes': 'Corrected batch note'}, content_type='application/json')
        self.assertEqual(response.json()['ambient_temp_start'], 8)
        data['start_time'] = '2026-09-10T08:30:00'
        response = self.client.put(detail_url, data, content_type='application/json')
        self.assertIsNone(response.json()['ambient_temp_start'])
        response = self.client.put(
            detail_url, {**data, 'ambient_temp_start': 25}, content_type='application/json',
        )
        self.assertEqual(response.status_code, 400)

    def test_database_rejects_inconsistent_event(self):
        start = datetime(2026, 9, 10, 8, 15, 30)
        for invalid in ({'end_time': start}, {'grain_moisture_end': 12}):
            with self.subTest(invalid=invalid), self.assertRaises(IntegrityError), transaction.atomic():
                DryingEvent.objects.create(dryer_source='dryer-1', start_time=start, **invalid)
