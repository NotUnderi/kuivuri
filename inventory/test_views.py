from decimal import Decimal

from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Container, StockItem, StockLocation, StockMovement
from .services import get_stock_quantity, post_stock_movement


@override_settings(DEMO_MODE=False, ROOT_URLCONF='kuivuri.urls')
class InventoryWebTests(TestCase):
    def test_create_stock_and_receive_at_a_tank_in_finnish(self):
        index = reverse('inventory_index')
        response = self.client.post(reverse('stock_item_create'), {
            'name': 'Diesel', 'category': 'fuel', 'base_unit': 'L',
        })
        self.assertRedirects(response, index)
        response = self.client.post(reverse('stock_location_create'), {
            'name': 'S-01', 'capacity_litres': '3000,5',
        }, HTTP_ACCEPT_LANGUAGE='fi')
        self.assertRedirects(response, index)
        tank = Container.objects.get()
        item = StockItem.objects.get()
        self.assertEqual(tank.capacity_litres, Decimal('3000.5'))
        response = self.client.post(reverse('stock_receive'), {
            'item': item.pk, 'destination': tank.location_id, 'quantity': '12,5',
        }, HTTP_ACCEPT_LANGUAGE='fi', follow=True)
        self.assertContains(response, '12,5')
        self.assertEqual(get_stock_quantity(item=item, location=tank.location), Decimal('12.5'))

    def test_overdraw_shows_a_form_error_and_preserves_the_ledger(self):
        item = StockItem.objects.create(name='Diesel', category='fuel', base_unit='L')
        source = StockLocation.objects.create(name='Tank')
        post_stock_movement(item=item, destination=source, quantity='10')
        response = self.client.post(reverse('stock_withdraw'), {
            'item': item.pk, 'source': source.pk, 'quantity': '11',
        }, HTTP_ACCEPT_LANGUAGE='fi')
        self.assertContains(response, 'Lähtöpaikassa ei ole riittävästi varastoa.')
        self.assertEqual(StockMovement.objects.count(), 1)
        self.assertEqual(get_stock_quantity(item=item, location=source), Decimal('10'))

    def test_transfer_requires_distinct_locations_and_updates_both_balances(self):
        item = StockItem.objects.create(name='Diesel', category='fuel', base_unit='L')
        source = StockLocation.objects.create(name='Tank A')
        destination = StockLocation.objects.create(name='Tank B')
        post_stock_movement(item=item, destination=source, quantity='10')
        path = reverse('stock_transfer')
        data = {'item': item.pk, 'source': source.pk, 'destination': source.pk, 'quantity': '4.5'}
        self.assertContains(self.client.post(path, data), 'Choose a different destination.')
        self.assertRedirects(
            self.client.post(path, {**data, 'destination': destination.pk}), reverse('inventory_index'),
        )
        self.assertEqual(get_stock_quantity(item=item, location=source), Decimal('5.5'))
        self.assertEqual(get_stock_quantity(item=item, location=destination), Decimal('4.5'))
