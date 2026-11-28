from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.core.validators import DecimalValidator
from django.db import transaction
from django.db.models import F

from .models import MAX_QUANTITY_UNITS, QUANTITY_DIGITS, QUANTITY_PLACES, QUANTITY_SCALE, StockBalance, StockMovement


class InsufficientInventory(ValidationError):
    pass


def get_stock_quantity(*, item, location):
    balance = StockBalance.objects.filter(item=item, location=location).first()
    return balance.quantity if balance is not None else Decimal('0')


@transaction.atomic
def post_stock_movement(*, item, quantity, source=None, destination=None, occurred_at=None):
    """Post an addition, withdrawal, or transfer with its balance changes."""
    if source is None and destination is None:
        raise ValidationError('A stock movement requires a source or destination.')
    if source is not None and destination is not None and source.pk == destination.pk:
        raise ValidationError('Source and destination must be different.')

    try:
        quantity = Decimal(str(quantity))
    except (InvalidOperation, ValueError) as error:
        raise ValidationError('Enter a valid stock quantity.') from error
    if not quantity.is_finite() or quantity <= 0:
        raise ValidationError('Stock quantity must be finite and positive.')
    DecimalValidator(QUANTITY_DIGITS, QUANTITY_PLACES)(quantity)
    units = int(quantity * QUANTITY_SCALE)

    changes = []
    if source is not None:
        changes.append((source.pk, -units))
    if destination is not None:
        changes.append((destination.pk, units))

    for location_id, change in sorted(changes):
        balances = StockBalance.objects.filter(item=item, location_id=location_id)
        if change < 0:
            updated = balances.filter(quantity_units__gte=-change).update(quantity_units=F('quantity_units') + change)
            if not updated:
                raise InsufficientInventory('Insufficient inventory at the source location.')
        else:
            available = balances.filter(quantity_units__lte=MAX_QUANTITY_UNITS - change)
            increase = F('quantity_units') + change
            if not available.update(quantity_units=increase):
                _, created = balances.get_or_create(
                    item=item, location_id=location_id, defaults={'quantity_units': change},
                )
                if not created and not available.update(quantity_units=increase):
                    raise ValidationError('Stock balance exceeds the maximum supported quantity.')

    movement_fields = {} if occurred_at is None else {'occurred_at': occurred_at}
    return StockMovement.objects.create(
        item=item, quantity_units=units, source=source, destination=destination, **movement_fields,
    )
