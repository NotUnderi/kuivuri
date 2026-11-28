from django import forms
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import DryingEvent


class DryingEventForm(forms.ModelForm):
    class Meta:
        model = DryingEvent
        fields = (
            'dryer_source', 'grain', 'start_time', 'end_time', 'ambient_temp_start',
            'ambient_temp_end', 'grain_moisture_start', 'grain_moisture_end', 'notes',
        )
        localized_fields = (
            'ambient_temp_start', 'ambient_temp_end', 'grain_moisture_start', 'grain_moisture_end',
        )
        widgets = {
            'start_time': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M:%S', attrs={'type': 'datetime-local', 'step': '1'},
            ),
            'end_time': forms.DateTimeInput(
                format='%Y-%m-%dT%H:%M:%S', attrs={'type': 'datetime-local', 'step': '1'},
            ),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def clean(self):
        cleaned_data = super().clean()
        for field in ('start_time', 'end_time'):
            value = cleaned_data.get(field)
            if value is not None and not settings.USE_TZ and timezone.is_aware(value):
                self.add_error(field, _('Enter a local time without a UTC offset.'))
        return cleaned_data
