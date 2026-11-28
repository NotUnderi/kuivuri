import io
from datetime import datetime, timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from farm.models import FuelEvent, HarvestEvent
from inventory.models import StockMovement
from temps.models import DryingEvent, FuelReport, Temperature


@override_settings(DEMO_MODE=True, ROOT_URLCONF='kuivuri.demo_urls')
class DemoTests(TestCase):
    def setUp(self):
        self.now = datetime.now().replace(second=0, microsecond=0)
        self.seed(self.now)

    def seed(self, now):
        with patch('farm.management.commands.seed_demo.datetime') as clock:
            clock.now.return_value = now
            call_command('seed_demo', stdout=io.StringIO())

    def test_demo_pages_render_for_anonymous_visitors_in_both_languages(self):
        pages = {
            'home': ('Farm Dashboard', 'Tilan yleiskatsaus'),
            'field_list': ('Fields', 'Pellot'),
            'machine_list': ('Machines', 'Koneet'),
            'fuel_list': ('Fuel Events', 'Tankkaukset'),
            'work_list': ('Work Events', 'Työkirjaukset'),
            'input_list': ('Input Events', 'Panoskirjaukset'),
            'harvest_list': ('Harvest Events', 'Satokirjaukset'),
            'index': ('Dryer Status', 'Kuivurin tila'),
            'drying_event_list': ('Drying Events', 'Kuivauserät'),
            'line_chart': ('Sensor history chart', 'Anturilukemien kuvaaja'),
            'inventory_index': ('Inventory', 'Varasto'),
        }
        for name, (english, finnish) in pages.items():
            for language, title in [('en', english), ('fi', finnish)]:
                with self.subTest(page=name, language=language):
                    response = self.client.get(reverse(name), HTTP_ACCEPT_LANGUAGE=language)
                    self.assertContains(response, f'<title>{title}</title>')
                    self.assertContains(response, f'<html lang="{language}">')
        self.assertContains(self.client.get(reverse('inventory_index')), '1827.875')
        self.assertContains(self.client.get(reverse('home'), HTTP_ACCEPT_LANGUAGE='fi'), 'Demotila')
        self.assertNotContains(self.client.get(reverse('home')), 'Save Fuel')
        self.assertNotContains(self.client.get(reverse('field_list')), 'Add field')
        events = self.client.get(reverse('drying_event_list'))
        self.assertContains(events, 'B-103')
        self.assertNotContains(events, 'Add drying event')
        self.assertNotContains(events, 'Edit drying event')

    def test_demo_write_endpoints_are_absent(self):
        for path in ('/machines/new/', '/fields/new/', '/fuel/new/', '/work/new/', '/input/new/',
                     '/harvest/new/', '/temps/temps/api/', '/temps/temps/fuel/', '/inventory/items/new/',
                     '/temps/drying-events/new/', '/temps/drying-events/1/edit/',
                     '/inventory/locations/new/',
                     '/inventory/receive/', '/inventory/withdraw/', '/inventory/transfer/'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)
                self.assertEqual(self.client.post(path).status_code, 404)

    def test_demo_drying_event_api_reads_samples_and_rejects_writes(self):
        list_url = reverse('drying_events_api')
        events = self.client.get(list_url).json()['results']
        self.assertEqual(len(events), 3)
        self.assertIsNone(events[0]['end_time'])
        self.assertEqual(events[0]['ambient_sensor_source'], 'DR-02')
        self.assertGreater(events[1]['duration_seconds'], 0)
        self.assertEqual(self.client.post(list_url, {}, content_type='application/json').status_code, 405)
        detail_url = reverse('drying_event_api', args=[events[0]['id']])
        self.assertEqual(self.client.get(detail_url).json(), events[0])
        self.assertEqual(self.client.put(detail_url, {}, content_type='application/json').status_code, 405)

    def test_reseed_refreshes_telemetry_without_duplicating_stock_or_farm_entries(self):
        counts = (Temperature.objects.count(), FuelReport.objects.count(), FuelEvent.objects.count(),
                  HarvestEvent.objects.count(), StockMovement.objects.count(), DryingEvent.objects.count())
        ongoing = DryingEvent.objects.get(end_time=None)
        refreshed_at = self.now + timedelta(minutes=5)
        if refreshed_at.year != self.now.year:
            refreshed_at = self.now - timedelta(minutes=5)
        self.seed(refreshed_at)
        self.assertEqual(Temperature.objects.latest('time').time, refreshed_at)
        self.assertEqual(FuelReport.objects.latest('timestamp').timestamp, int(refreshed_at.timestamp()))
        ongoing.refresh_from_db()
        self.assertEqual(ongoing.start_time, refreshed_at - timedelta(minutes=85))
        self.assertEqual(ongoing.ambient_temp_start, Temperature.objects.get(
            source='DR-02', time=ongoing.start_time,
        ).temp)
        self.assertEqual(counts, (
            Temperature.objects.count(), FuelReport.objects.count(), FuelEvent.objects.count(),
            HarvestEvent.objects.count(), StockMovement.objects.count(), DryingEvent.objects.count(),
        ))

    def test_chart_localizes_labels_and_keeps_numeric_data_identical(self):
        path = reverse('line_chart_json')
        english = self.client.get(path, {'minutes': '30'}, HTTP_ACCEPT_LANGUAGE='en').json()
        finnish = self.client.get(path, {'minutes': '30'}, HTTP_ACCEPT_LANGUAGE='fi').json()
        self.assertTrue(english['labels'])
        self.assertEqual(english['labels'], finnish['labels'])
        self.assertEqual(english['datasets'][0]['label'], 'DR-01 (Temperature)')
        self.assertEqual(finnish['datasets'][0]['label'], 'DR-01 (Lämpötila)')
        self.assertEqual(english['datasets'][0]['data'], finnish['datasets'][0]['data'])
        self.assertEqual(english['fuel_consumption_l_per_hour'], {'DR-01': 30.0})
        self.assertEqual(finnish['fuel_consumption_l_per_hour'], {'DR-01': 30.0})
