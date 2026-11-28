from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models, router
from django.db.models import F, Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


QUANTITY_DIGITS = 18
QUANTITY_PLACES = 5
QUANTITY_SCALE = 10 ** QUANTITY_PLACES
MAX_QUANTITY_UNITS = 10 ** QUANTITY_DIGITS - 1


class StockItem(models.Model):
    class Category(models.TextChoices):
        FUEL = 'fuel', _('Fuel')
        FERTILIZER = 'fertilizer', _('Fertilizer')
        ENGINE_OIL = 'engine_oil', _('Engine oil')
        HYDRAULIC_OIL = 'hydraulic_oil', _('Hydraulic oil')
        SPARE_PART = 'spare_part', _('Spare part')
        OTHER = 'other', _('Other')

    class Unit(models.TextChoices):
        LITRE = 'L', _('Litre')
        KILOGRAM = 'kg', _('Kilogram')
        PIECE = 'pcs', _('Piece')

    name = models.CharField(max_length=150)
    category = models.CharField(max_length=20, choices=Category.choices)
    base_unit = models.CharField(max_length=3, choices=Unit.choices)


class StockLocation(models.Model):
    name = models.CharField(max_length=150, unique=True)


class Container(models.Model):
    location = models.OneToOneField(StockLocation, on_delete=models.PROTECT)
    capacity_litres = models.DecimalField(max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES)

    class Meta:
        constraints = [
            models.CheckConstraint(check=Q(capacity_litres__gt=0), name='inventory_container_positive_capacity'),
        ]


class StockBalance(models.Model):
    item = models.ForeignKey(StockItem, on_delete=models.PROTECT)
    location = models.ForeignKey(StockLocation, on_delete=models.PROTECT)
    quantity_units = models.BigIntegerField(default=0, editable=False)

    @property
    def quantity(self):
        return Decimal(self.quantity_units).scaleb(-QUANTITY_PLACES)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['item', 'location'], name='inventory_balance_item_location_unique'),
            models.CheckConstraint(
                check=Q(quantity_units__gte=0, quantity_units__lte=MAX_QUANTITY_UNITS),
                name='inventory_balance_quantity_in_range',
            ),
        ]


class StockMovement(models.Model):
    item = models.ForeignKey(StockItem, on_delete=models.PROTECT)
    quantity_units = models.BigIntegerField(editable=False)
    source = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, null=True, blank=True, related_name='outgoing_movements',
    )
    destination = models.ForeignKey(
        StockLocation, on_delete=models.PROTECT, null=True, blank=True, related_name='incoming_movements',
    )
    occurred_at = models.DateTimeField(default=timezone.now)
    recorded_at = models.DateTimeField(auto_now_add=True)

    @property
    def quantity(self):
        return Decimal(self.quantity_units).scaleb(-QUANTITY_PLACES)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(quantity_units__gt=0, quantity_units__lte=MAX_QUANTITY_UNITS),
                name='inventory_movement_quantity_in_range',
            ),
            models.CheckConstraint(
                check=Q(source__isnull=False) | Q(destination__isnull=False),
                name='inventory_movement_has_location',
            ),
            models.CheckConstraint(
                check=Q(source__isnull=True) | Q(destination__isnull=True) | ~Q(source=F('destination')),
                name='inventory_movement_distinct_locations',
            ),
        ]
        indexes = [models.Index(fields=['item', 'occurred_at'], name='inventory_movement_item_time')]


class CatalogIssuer(models.Model):
    name = models.CharField(max_length=150, unique=True)


class Part(models.Model):
    item = models.OneToOneField(StockItem, on_delete=models.PROTECT)
    manufacturer = models.ForeignKey(CatalogIssuer, on_delete=models.PROTECT, related_name='manufactured_parts')


class PartNumber(models.Model):
    part = models.ForeignKey(Part, on_delete=models.PROTECT, related_name='numbers')
    issuer = models.ForeignKey(CatalogIssuer, on_delete=models.PROTECT)
    namespace = models.CharField(max_length=100, blank=True)
    number = models.CharField(max_length=100)
    lookup_number = models.CharField(max_length=100, editable=False)
    preferred = models.BooleanField(default=False)
    retired = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        self.lookup_number = self.number.strip().upper()
        if not self.lookup_number or len(self.lookup_number) > self._meta.get_field('lookup_number').max_length:
            raise ValidationError({'number': 'Enter a valid part number.'})
        if kwargs.get('update_fields') is not None and 'number' in kwargs['update_fields']:
            kwargs['update_fields'] = {*kwargs['update_fields'], 'lookup_number'}
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['issuer', 'namespace', 'lookup_number'], name='inventory_part_number_unique',
            ),
        ]


class MachineModel(models.Model):
    manufacturer = models.ForeignKey(CatalogIssuer, on_delete=models.PROTECT)
    name = models.CharField(max_length=150)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['manufacturer', 'name'], name='inventory_machine_model_unique'),
        ]


class MachineModelAssignment(models.Model):
    machine = models.OneToOneField('farm.Machine', on_delete=models.CASCADE)
    machine_model = models.ForeignKey(MachineModel, on_delete=models.PROTECT)


class PartFitment(models.Model):
    part = models.ForeignKey(Part, on_delete=models.PROTECT, related_name='fitments')
    machine_model = models.ForeignKey(MachineModel, on_delete=models.PROTECT, related_name='part_fitments')
    variant = models.CharField(max_length=100, blank=True)
    engine = models.CharField(max_length=100, blank=True)
    serial_from = models.CharField(max_length=100, blank=True)
    serial_to = models.CharField(max_length=100, blank=True)
    evidence = models.TextField(blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['part', 'machine_model', 'variant', 'engine', 'serial_from', 'serial_to'],
                name='inventory_part_fitment_unique',
            ),
        ]


class PartSupersession(models.Model):
    old_part = models.ForeignKey(Part, on_delete=models.PROTECT, related_name='supersessions')
    replacement = models.ForeignKey(Part, on_delete=models.PROTECT, related_name='supersedes')
    effective_on = models.DateField(null=True, blank=True)
    evidence = models.TextField(blank=True)
    restrictions = models.TextField(blank=True)

    def save(self, *args, **kwargs):
        database = kwargs.get('using') or router.db_for_write(type(self), instance=self)
        if self.old_part_id is not None and self.replacement_id is not None:
            links = type(self).objects.using(database).exclude(pk=self.pk)
            frontier = {self.replacement_id}
            visited = set()
            while frontier:
                if self.old_part_id in frontier:
                    raise ValidationError({'replacement': 'Supersession cannot form a cycle.'})
                visited.update(frontier)
                frontier = set(links.filter(old_part_id__in=frontier).values_list('replacement_id', flat=True)) - visited
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.CheckConstraint(check=~Q(old_part=F('replacement')), name='inventory_supersession_distinct_parts'),
            models.UniqueConstraint(fields=['old_part', 'replacement'], name='inventory_supersession_unique'),
        ]
