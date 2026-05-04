from django import forms
from .models import Machine, Field, FuelEvent, WorkEvent, InputEvent, HarvestEvent


class MachineForm(forms.ModelForm):
    class Meta:
        model = Machine
        fields = '__all__'


class FieldForm(forms.ModelForm):
    class Meta:
        model = Field
        fields = '__all__'


class FuelEventForm(forms.ModelForm):
    class Meta:
        model = FuelEvent
        fields = '__all__'


class WorkEventForm(forms.ModelForm):
    class Meta:
        model = WorkEvent
        fields = '__all__'


class InputEventForm(forms.ModelForm):
    class Meta:
        model = InputEvent
        fields = '__all__'


class HarvestEventForm(forms.ModelForm):
    class Meta:
        model = HarvestEvent
        fields = '__all__'