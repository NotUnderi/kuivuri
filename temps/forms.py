from django import forms
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import DryingEvent


class DryingEventForm(forms.ModelForm):
    class Meta:
        model = DryingEvent
        fields = (
            'dryer_source', 'grain', 'start_time', 'end_time', 'ambient_sensor_source',
            'grain_moisture_start', 'grain_moisture_end', 'notes',
        )
        localized_fields = ('grain_moisture_start', 'grain_moisture_end')
        help_texts = {
            'ambient_sensor_source': _('Leave blank to use the configured outdoor sensor.'),
        }
        widgets = {
            'start_time': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M:%S', attrs={'type': 'datetime-local', 'step': '1'},
            ),
            'end_time': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M:%S', attrs={'type': 'datetime-local', 'step': '1'},
            ),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def clean_ambient_sensor_source(self):
        source = self.cleaned_data['ambient_sensor_source']
        if source:
            return source
        return self.fields['ambient_sensor_source'].clean(settings.DRYER_AMBIENT_SENSOR_SOURCE)

    def clean(self):
        cleaned_data = super().clean()
        for field in ('start_time', 'end_time'):
            value = cleaned_data.get(field)
            if value is not None and not settings.USE_TZ and timezone.is_aware(value):
                self.add_error(field, _('Enter a local time without a UTC offset.'))
        return cleaned_data

    def save(self, commit=True):
        event = super().save(commit=False)
        same_source = self.initial.get('ambient_sensor_source') == event.ambient_sensor_source
        event.refresh_ambient_temperatures(
            preserve_start=same_source and self.initial.get('start_time') == event.start_time,
            preserve_end=same_source and self.initial.get('end_time') == event.end_time,
        )
        if commit:
            event.save()
        return event
