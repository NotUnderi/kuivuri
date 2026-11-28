from django.db import models


class Temperature(models.Model):
    temp = models.FloatField(null = False, blank = False)
    humidity = models.FloatField(null = False, blank = False)
    source = models.CharField(max_length=100, null=False, blank=False)  
    time = models.DateTimeField()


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

