from django import forms
from django.utils.translation import gettext_lazy as _
from .models import Machine, Field, FuelEvent, WorkEvent, InputEvent, HarvestEvent


class LocalizedFarmForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field, forms.FloatField):
                field.widget.attrs['inputmode'] = 'decimal'

    class Meta:
        localized_fields = '__all__'
        labels = {
            'name': _('Name'),
            'tank_size': _('Tank capacity (L)'),
            'area_ha': _('Area (ha)'),
            'machine': _('Machine'),
            'field': _('Field'),
            'fuel_amount': _('Fuel amount (L)'),
            'time': _('Time'),
            'task_type': _('Task type'),
            'engine_hours': _('Engine hours'),
            'seed_amount': _('Seed amount'),
            'fertilizer_amount': _('Fertilizer amount'),
            'starter_amount': _('Starter amount'),
            'grain_amount': _('Grain volume (m³)'),
            'grain_weight': _('Grain test weight (kg/hl)'),
            'grain_moisture': _('Grain moisture (%)'),
        }


class MachineForm(LocalizedFarmForm):
    class Meta(LocalizedFarmForm.Meta):
        model = Machine
        fields = '__all__'


class FieldForm(LocalizedFarmForm):
    class Meta(LocalizedFarmForm.Meta):
        model = Field
        fields = '__all__'


class FuelEventForm(LocalizedFarmForm):
    class Meta(LocalizedFarmForm.Meta):
        model = FuelEvent
        fields = '__all__'


class WorkEventForm(LocalizedFarmForm):
    class Meta(LocalizedFarmForm.Meta):
        model = WorkEvent
        fields = '__all__'


class InputEventForm(LocalizedFarmForm):
    class Meta(LocalizedFarmForm.Meta):
        model = InputEvent
        fields = '__all__'


class HarvestEventForm(LocalizedFarmForm):
    class Meta(LocalizedFarmForm.Meta):
        model = HarvestEvent
        fields = '__all__'
