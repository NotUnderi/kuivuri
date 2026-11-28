from decimal import Decimal

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import QUANTITY_DIGITS, QUANTITY_PLACES, StockItem, StockLocation


class StockItemForm(forms.ModelForm):
    class Meta:
        model = StockItem
        fields = ['name', 'category', 'base_unit']
        labels = {'name': _('Name'), 'category': _('Category'), 'base_unit': _('Base unit')}


class StockLocationForm(forms.ModelForm):
    capacity_litres = forms.DecimalField(
        label=_('Tank capacity (L)'), required=False, localize=True,
        max_digits=QUANTITY_DIGITS, decimal_places=QUANTITY_PLACES, min_value=Decimal('0.00001'),
        help_text=_('Leave blank for a shelf, bin, or other storage location.'),
        widget=forms.TextInput(attrs={'inputmode': 'decimal'}),
    )

    class Meta:
        model = StockLocation
        fields = ['name']
        labels = {'name': _('Name')}

class ItemChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, item):
        return f'{item.name} · {item.get_base_unit_display()}'


class LocationChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, location):
        return location.name


class StockMovementForm(forms.Form):
    item = ItemChoiceField(queryset=StockItem.objects.order_by('name'), label=_('Item'))
    quantity = forms.DecimalField(
        label=_('Quantity'), localize=True, max_digits=QUANTITY_DIGITS,
        decimal_places=QUANTITY_PLACES, min_value=Decimal('0.00001'),
        widget=forms.TextInput(attrs={'inputmode': 'decimal'}),
    )
    source = LocationChoiceField(queryset=StockLocation.objects.order_by('name'), label=_('From'))
    destination = LocationChoiceField(queryset=StockLocation.objects.order_by('name'), label=_('To'))

    def __init__(self, *args, operation, **kwargs):
        super().__init__(*args, **kwargs)
        if operation == 'receive':
            del self.fields['source']
        elif operation == 'withdraw':
            del self.fields['destination']

    def clean(self):
        values = super().clean()
        if values.get('source') and values['source'] == values.get('destination'):
            self.add_error('destination', _('Choose a different destination.'))
        return values
