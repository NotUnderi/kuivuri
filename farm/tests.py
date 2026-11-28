from django.core.management import CommandError, call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Field, FuelEvent, Machine, TaskType, WorkEvent


@override_settings(DEMO_MODE=False, ROOT_URLCONF='kuivuri.urls')
class FarmLocalizationTests(TestCase):
    def setUp(self):
        self.machine = Machine.objects.create(name='Valtra', tank_size=120.5)
        field = Field.objects.create(name='Koivupelto', area_ha=10.5)
        WorkEvent.objects.create(machine=self.machine, field=field, task_type=TaskType.SEEDING, engine_hours=2.5)

    def test_defaults_to_english_and_renders_english_choices(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, '<html lang="en">')
        self.assertContains(response, 'Farm Dashboard')
        self.assertContains(response, 'Seeding')
        self.assertContains(response, '2.5 h')
        self.assertContains(response, '"machine-tanks"')
        self.assertContains(response, '120.5')

    def test_language_switch_persists_and_preserves_dashboard_year(self):
        dashboard = f"{reverse('home')}?year={timezone.now().year}"
        client = Client(enforce_csrf_checks=True)
        client.get(dashboard)
        token = client.cookies['csrftoken'].value
        response = client.post(reverse('set_language'), {
            'language': 'fi', 'next': dashboard, 'csrfmiddlewaretoken': token,
        }, follow=True)
        self.assertRedirects(response, dashboard)
        self.assertContains(response, '<html lang="fi">')
        self.assertContains(response, 'Tilan yleiskatsaus')
        self.assertContains(response, 'Kylvö')
        self.assertContains(response, '2,5 h')
        self.assertContains(response, '120.5')
        self.assertContains(client.get(reverse('field_list')), 'Lisää pelto')

    def test_finnish_fuel_form_accepts_decimal_comma(self):
        response = self.client.post(reverse('fuel_create'), {
            'machine': self.machine.pk, 'fuel_amount': '12,5', 'time': '8.9.2026 13.40',
        }, HTTP_ACCEPT_LANGUAGE='fi')
        self.assertRedirects(response, reverse('fuel_list'))
        self.assertEqual(FuelEvent.objects.get().fuel_amount, 12.5)

    def test_seeder_is_disabled_for_normal_settings(self):
        with self.assertRaisesMessage(CommandError, 'kuivuri.demo_settings'):
            call_command('seed_demo')

    def test_dashboard_vehicle_action_creates_a_vehicle(self):
        path = reverse('machine_create')
        self.assertContains(self.client.get(reverse('home')), f'href="{path}"')
        response = self.client.post(path, {'name': 'Combine', 'tank_size': '250'})
        self.assertRedirects(response, reverse('machine_list'))
        self.assertTrue(Machine.objects.filter(name='Combine', tank_size=250).exists())
