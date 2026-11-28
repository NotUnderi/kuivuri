from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import CatalogIssuer, Part, PartNumber, PartSupersession, StockBalance, StockItem, StockLocation, StockMovement
from .services import InsufficientInventory, get_stock_quantity, post_stock_movement


class StockMovementTests(TestCase):
    def setUp(self):
        self.fuel = StockItem.objects.create(name='Dryer fuel', category='fuel', base_unit='L')
        self.tank = StockLocation.objects.create(name='Dryer tank')

    def test_additions_credit_location_and_record_movements(self):
        receipt = post_stock_movement(item=self.fuel, destination=self.tank, quantity='10.00125')
        post_stock_movement(item=self.fuel, destination=self.tank, quantity='0.00125')

        self.assertIsNone(receipt.source)
        self.assertEqual(receipt.destination, self.tank)
        self.assertEqual(receipt.quantity, Decimal('10.00125'))
        self.assertEqual(get_stock_quantity(item=self.fuel, location=self.tank), Decimal('10.00250'))
        self.assertEqual(StockMovement.objects.count(), 2)

    def test_withdrawals_can_reduce_balance_to_exactly_zero(self):
        post_stock_movement(item=self.fuel, destination=self.tank, quantity='0.3')
        withdrawal = post_stock_movement(item=self.fuel, source=self.tank, quantity='0.1')
        post_stock_movement(item=self.fuel, source=self.tank, quantity='0.2')

        self.assertEqual(withdrawal.source, self.tank)
        self.assertIsNone(withdrawal.destination)
        self.assertEqual(get_stock_quantity(item=self.fuel, location=self.tank), Decimal('0'))
        self.assertEqual(StockMovement.objects.count(), 3)

    def test_insufficient_withdrawal_leaves_balance_and_ledger_intact(self):
        post_stock_movement(item=self.fuel, destination=self.tank, quantity='1')
        with self.assertRaises(InsufficientInventory):
            post_stock_movement(item=self.fuel, source=self.tank, quantity='1.00001')

        self.assertEqual(get_stock_quantity(item=self.fuel, location=self.tank), Decimal('1'))
        self.assertEqual(StockMovement.objects.count(), 1)

    def test_insufficient_transfer_rolls_back_destination_credit(self):
        destination = self.tank
        source = StockLocation.objects.create(name='Empty tank')
        with self.assertRaises(InsufficientInventory):
            post_stock_movement(item=self.fuel, source=source, destination=destination, quantity='1')

        self.assertFalse(StockBalance.objects.exists())
        self.assertFalse(StockMovement.objects.exists())

    def test_transfer_debits_source_and_credits_destination(self):
        destination = StockLocation.objects.create(name='Other tank')
        post_stock_movement(item=self.fuel, destination=self.tank, quantity='5')
        post_stock_movement(item=self.fuel, source=self.tank, destination=destination, quantity='2')

        self.assertEqual(get_stock_quantity(item=self.fuel, location=self.tank), Decimal('3'))
        self.assertEqual(get_stock_quantity(item=self.fuel, location=destination), Decimal('2'))

    def test_database_rejects_negative_balance(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            StockBalance.objects.create(item=self.fuel, location=self.tank, quantity_units=-1)


class PartCatalogTests(TestCase):
    def test_alternate_numbers_and_supersession_preserve_part_identity(self):
        issuer = CatalogIssuer.objects.create(name='Manufacturer')
        old_item = StockItem.objects.create(name='Old filter', category='spare_part', base_unit='pcs')
        new_item = StockItem.objects.create(name='New filter', category='spare_part', base_unit='pcs')
        old_part = Part.objects.create(item=old_item, manufacturer=issuer)
        new_part = Part.objects.create(item=new_item, manufacturer=issuer)
        PartNumber.objects.create(part=old_part, issuer=issuer, number='A123', retired=True)
        PartNumber.objects.create(part=old_part, issuer=issuer, number='b456', preferred=True)
        PartSupersession.objects.create(old_part=old_part, replacement=new_part)

        self.assertEqual(PartNumber.objects.get(lookup_number='B456').part, old_part)
        self.assertEqual(old_part.numbers.count(), 2)
        self.assertEqual(old_part.supersessions.get().replacement, new_part)
        with self.assertRaises(ValidationError):
            PartSupersession.objects.create(old_part=new_part, replacement=old_part)
