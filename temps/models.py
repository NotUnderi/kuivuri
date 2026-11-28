from datetime import timedelta
from math import isfinite

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.utils.translation import gettext_lazy as _


class Temperature(models.Model):
    temp = models.FloatField(null = False, blank = False)
    humidity = models.FloatField(null = False, blank = False)
    source = models.CharField(max_length=100, null=False, blank=False)  
    time = models.DateTimeField()

    class Meta:
        indexes = [models.Index(fields=['source', 'time'], name='temperature_source_time_idx')]


    def __str__(self):
        return f"{self.source} - {self.temp}°C, {self.humidity}% at {self.time}"


class FuelReport(models.Model):
    source = models.CharField(max_length=100)
    timestamp = models.PositiveBigIntegerField(db_index=True)
    pulse_count = models.PositiveBigIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['source', 'timestamp'], name='unique_fuel_report_timestamp'),
        ]


class DryingEvent(models.Model):
    dryer_source = models.CharField(_('Dryer identifier'), max_length=100)
    grain = models.CharField(_('Grain or batch'), max_length=100, blank=True)
    start_time = models.DateTimeField(_('Start time'))
    end_time = models.DateTimeField(
        _('End time'), blank=True, null=True, help_text=_('Leave blank while drying is in progress.'),
    )
    ambient_sensor_source = models.CharField(_('Outdoor sensor identifier'), max_length=100, blank=True)
    ambient_temp_start = models.FloatField(_('Ambient temperature at start (°C)'), blank=True, null=True)
    ambient_temp_end = models.FloatField(_('Ambient temperature at end (°C)'), blank=True, null=True)
    grain_moisture_start = models.FloatField(
        _('Grain moisture at start (%)'), blank=True, null=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    grain_moisture_end = models.FloatField(
        _('Grain moisture at end (%)'), blank=True, null=True,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    notes = models.TextField(_('Notes'), blank=True)

    class Meta:
        ordering = ['-start_time', '-pk']
        indexes = [models.Index(fields=['-start_time', '-id'], name='drying_event_start_idx')]
        constraints = [
            models.CheckConstraint(
                check=Q(end_time__isnull=True) | Q(end_time__gt=F('start_time')),
                name='drying_event_end_after_start',
            ),
            models.CheckConstraint(
                check=Q(end_time__isnull=False) | Q(ambient_temp_end__isnull=True, grain_moisture_end__isnull=True),
                name='drying_event_end_measurements',
            ),
        ]

    def clean(self):
        if self.end_time is None:
            if self.grain_moisture_end is not None:
                raise ValidationError({'end_time': _('Enter an end time to record end measurements.')})
        elif self.start_time is not None and self.end_time <= self.start_time:
            raise ValidationError({'end_time': _('End time must be after start time.')})

    def refresh_ambient_temperatures(self, preserve_start=False, preserve_end=False):
        self.ambient_temp_start = self._ambient_at(
            self.start_time, self.ambient_temp_start if preserve_start else None,
        )
        self.ambient_temp_end = self._ambient_at(
            self.end_time, self.ambient_temp_end if preserve_end else None,
        )

    def _ambient_at(self, boundary, fallback):
        if boundary is None:
            return None
        if self.ambient_sensor_source:
            readings = Temperature.objects.filter(
                source=self.ambient_sensor_source, time__range=(boundary - timedelta(minutes=5), boundary),
            ).order_by('-time', '-pk').values_list('temp', flat=True)
            return next((temp for temp in readings if isfinite(temp)), fallback)
        return fallback

    @property
    def duration_seconds(self):
        if self.end_time is not None:
            return (self.end_time - self.start_time).total_seconds()

