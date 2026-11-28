from datetime import datetime, timedelta
from math import sin

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from farm.models import Field, FuelEvent, HarvestEvent, InputEvent, Machine, TaskType, WorkEvent
from inventory.models import Container, StockItem, StockLocation, StockMovement
from inventory.services import post_stock_movement
from temps.models import DryingEvent, FuelReport, Temperature


class Command(BaseCommand):
    help = 'Load sample farm and inventory records and refresh demo dryer telemetry and drying events.'

    def handle(self, *args, **options):
        if not settings.DEMO_MODE or settings.ROOT_URLCONF != 'kuivuri.demo_urls':
            raise CommandError('Run seed_demo with --settings=kuivuri.demo_settings.')
        self.seed(datetime.now().replace(second=0, microsecond=0))
        self.stdout.write(self.style.SUCCESS('Demo data is ready.'))

    @transaction.atomic
    def seed(self, now):
        tractor, _ = Machine.objects.update_or_create(name='Valtra N155', defaults={'tank_size': 230})
        combine, _ = Machine.objects.update_or_create(name='Sampo Rosenlew C12', defaults={'tank_size': 350})
        for index, (name, area) in enumerate([('Koivupelto', 12.5), ('Rantapelto', 8.4)]):
            field, _ = Field.objects.update_or_create(name=name, defaults={'area_ha': area})
            spring = now.replace(month=5, day=12 + index, hour=8, minute=0)
            autumn = now.replace(month=9, day=8 + index, hour=10, minute=0)
            FuelEvent.objects.update_or_create(machine=tractor, time=spring, defaults={'fuel_amount': 84.5})
            FuelEvent.objects.update_or_create(machine=combine, time=autumn, defaults={'fuel_amount': 118.75})
            WorkEvent.objects.update_or_create(
                machine=tractor, field=field, task_type=TaskType.SEEDING, time=spring,
                defaults={'engine_hours': 3.25 + index},
            )
            WorkEvent.objects.update_or_create(
                machine=combine, field=field, task_type=TaskType.HARVESTING, time=autumn,
                defaults={'engine_hours': 4.5 + index},
            )
            InputEvent.objects.update_or_create(
                field=field, time=spring,
                defaults={'seed_amount': area * 190, 'fertilizer_amount': area * 270, 'starter_amount': area * 15},
            )
            HarvestEvent.objects.update_or_create(
                field=field, time=autumn,
                defaults={'grain_amount': area * 8, 'grain_weight': 78, 'grain_moisture': 19.5},
            )

        tank, _ = StockLocation.objects.get_or_create(name='S-01')
        store, _ = StockLocation.objects.get_or_create(name='V-01')
        Container.objects.update_or_create(location=tank, defaults={'capacity_litres': 3000})
        for name, category, unit, location, received, used in [
            ('Diesel', StockItem.Category.FUEL, StockItem.Unit.LITRE, tank, '2000', '172.125'),
            ('NPK 20-5-10', StockItem.Category.FERTILIZER, StockItem.Unit.KILOGRAM, store, '5000', '750'),
            ('ISO VG 46', StockItem.Category.HYDRAULIC_OIL, StockItem.Unit.LITRE, store, '60', '12.5'),
            ('HF-150', StockItem.Category.SPARE_PART, StockItem.Unit.PIECE, store, '12', '2'),
        ]:
            item, _ = StockItem.objects.get_or_create(name=name, category=category, defaults={'base_unit': unit})
            if not StockMovement.objects.filter(item=item).exists():
                post_stock_movement(
                    item=item, destination=location, quantity=received, occurred_at=now - timedelta(days=7),
                )
                post_stock_movement(item=item, source=location, quantity=used, occurred_at=now)

        readings = []
        sources = {'DR-01': (43, 32), 'DR-02': (12, 65)}
        ambient_temperatures = {}
        for source, (temperature, humidity) in sources.items():
            for minutes in range(0, 481, 5):
                cycle = sin(minutes / 29)
                reading = Temperature(
                    source=source, time=now - timedelta(minutes=minutes),
                    temp=round(temperature + cycle * 2.5, 1), humidity=round(humidity - cycle * 4, 1),
                )
                readings.append(reading)
                if source == 'DR-02':
                    ambient_temperatures[minutes] = reading.temp
        Temperature.objects.filter(source__in=sources).delete()
        Temperature.objects.bulk_create(readings)

        for batch, start, end, initial_moisture, final_moisture in [
            ('B-101', 465, 310, 20.1, 13.3),
            ('B-102', 285, 110, 21.4, 13.6),
            ('B-103', 85, None, 19.8, None),
        ]:
            DryingEvent.objects.update_or_create(dryer_source='DR-01', grain=batch, defaults={
                'start_time': now - timedelta(minutes=start),
                'end_time': now - timedelta(minutes=end) if end is not None else None,
                'ambient_temp_start': ambient_temperatures[start],
                'ambient_temp_end': ambient_temperatures.get(end),
                'grain_moisture_start': initial_moisture,
                'grain_moisture_end': final_moisture,
            })

        meter_source = 'DR-01'
        latest_timestamp = int(now.timestamp())
        FuelReport.objects.filter(source=meter_source).delete()
        FuelReport.objects.bulk_create([
            FuelReport(
                source=meter_source,
                timestamp=latest_timestamp - (480 - minutes) * 60,
                pulse_count=(minutes // 5) * 2000,
            )
            for minutes in range(0, 481, 5)
        ])
