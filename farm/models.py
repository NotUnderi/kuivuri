from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

class Machine(models.Model):
    name = models.CharField(max_length=100, null=False, blank=False)
    tank_size = models.FloatField(null=False, blank=False)
    def __str__(self):
        return self.name


class Field(models.Model):
    name = models.CharField(max_length=100, null=False, blank=False)
    area_ha = models.FloatField(null=False, blank=False)
    def __str__(self):
        return self.name

class TaskType(models.TextChoices):
    PLOWING = 'PLOWING', _('Plowing')
    SEEDING = 'SEEDING', _('Seeding')
    FERTILIZING = 'FERTILIZING', _('Fertilizing')
    HARVESTING = 'HARVESTING', _('Harvesting')


class FuelEvent(models.Model):
    machine = models.ForeignKey(Machine, on_delete=models.CASCADE)
    fuel_amount = models.FloatField(null=False, blank=False)
    time = models.DateTimeField(default=timezone.now)

class WorkEvent(models.Model):
    machine = models.ForeignKey(Machine, on_delete=models.CASCADE)
    field = models.ForeignKey(Field, on_delete=models.CASCADE)
    task_type = models.CharField(max_length=20, choices=TaskType.choices)
    time = models.DateTimeField(default=timezone.now)
    engine_hours = models.FloatField()

class InputEvent(models.Model):
    field = models.ForeignKey(Field, on_delete=models.CASCADE)
    seed_amount = models.FloatField(null=True, blank=True)
    fertilizer_amount = models.FloatField(null=True, blank=True)
    starter_amount = models.FloatField(null=True, blank=True)
    time = models.DateTimeField(default=timezone.now)

class HarvestEvent(models.Model):
    field = models.ForeignKey(Field, on_delete=models.CASCADE)
    grain_amount = models.FloatField(null=True, blank=True)     ### cubic meters
    grain_weight = models.FloatField(null=True, blank=True)    ### kg/hectoliter
    grain_moisture = models.FloatField(null=True, blank=True)
    time = models.DateTimeField(default=timezone.now)