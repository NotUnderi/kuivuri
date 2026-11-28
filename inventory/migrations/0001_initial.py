from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ('farm', '0004_harvestevent_grain_amount'),
    ]

    operations = [
        migrations.CreateModel(
            name='CatalogIssuer',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150, unique=True)),
            ],
        ),
        migrations.CreateModel(
            name='MachineModel',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150)),
                ('manufacturer', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='inventory.catalogissuer')),
            ],
        ),
        migrations.CreateModel(
            name='Part',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ],
        ),
        migrations.CreateModel(
            name='StockItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150)),
                ('category', models.CharField(choices=[('fuel', 'Fuel'), ('fertilizer', 'Fertilizer'), ('engine_oil', 'Engine oil'), ('hydraulic_oil', 'Hydraulic oil'), ('spare_part', 'Spare part'), ('other', 'Other')], max_length=20)),
                ('base_unit', models.CharField(choices=[('L', 'Litre'), ('kg', 'Kilogram'), ('pcs', 'Piece')], max_length=3)),
            ],
        ),
        migrations.CreateModel(
            name='StockLocation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=150, unique=True)),
            ],
        ),
        migrations.CreateModel(
            name='StockBalance',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('quantity_units', models.BigIntegerField(default=0, editable=False)),
                ('item', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='inventory.stockitem')),
                ('location', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='inventory.stocklocation')),
            ],
        ),
        migrations.CreateModel(
            name='PartSupersession',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('effective_on', models.DateField(blank=True, null=True)),
                ('evidence', models.TextField(blank=True)),
                ('restrictions', models.TextField(blank=True)),
                ('old_part', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='supersessions', to='inventory.part')),
                ('replacement', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='supersedes', to='inventory.part')),
            ],
        ),
        migrations.CreateModel(
            name='PartNumber',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('namespace', models.CharField(blank=True, max_length=100)),
                ('number', models.CharField(max_length=100)),
                ('lookup_number', models.CharField(editable=False, max_length=100)),
                ('preferred', models.BooleanField(default=False)),
                ('retired', models.BooleanField(default=False)),
                ('issuer', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='inventory.catalogissuer')),
                ('part', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='numbers', to='inventory.part')),
            ],
        ),
        migrations.CreateModel(
            name='PartFitment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('variant', models.CharField(blank=True, max_length=100)),
                ('engine', models.CharField(blank=True, max_length=100)),
                ('serial_from', models.CharField(blank=True, max_length=100)),
                ('serial_to', models.CharField(blank=True, max_length=100)),
                ('evidence', models.TextField(blank=True)),
                ('machine_model', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='part_fitments', to='inventory.machinemodel')),
                ('part', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='fitments', to='inventory.part')),
            ],
        ),
        migrations.AddField(
            model_name='part',
            name='item',
            field=models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to='inventory.stockitem'),
        ),
        migrations.AddField(
            model_name='part',
            name='manufacturer',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='manufactured_parts', to='inventory.catalogissuer'),
        ),
        migrations.CreateModel(
            name='MachineModelAssignment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('machine', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to='farm.machine')),
                ('machine_model', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='inventory.machinemodel')),
            ],
        ),
        migrations.CreateModel(
            name='Container',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('capacity_litres', models.DecimalField(decimal_places=5, max_digits=18)),
                ('location', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to='inventory.stocklocation')),
            ],
        ),
        migrations.CreateModel(
            name='StockMovement',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('quantity_units', models.BigIntegerField(editable=False)),
                ('occurred_at', models.DateTimeField(default=django.utils.timezone.now)),
                ('recorded_at', models.DateTimeField(auto_now_add=True)),
                ('destination', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='incoming_movements', to='inventory.stocklocation')),
                ('item', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to='inventory.stockitem')),
                ('source', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='outgoing_movements', to='inventory.stocklocation')),
            ],
            options={
                'indexes': [models.Index(fields=['item', 'occurred_at'], name='inventory_movement_item_time')],
            },
        ),
        migrations.AddConstraint(
            model_name='stockmovement',
            constraint=models.CheckConstraint(check=models.Q(('quantity_units__gt', 0), ('quantity_units__lte', 999999999999999999)), name='inventory_movement_quantity_in_range'),
        ),
        migrations.AddConstraint(
            model_name='stockmovement',
            constraint=models.CheckConstraint(check=models.Q(('source__isnull', False), ('destination__isnull', False), _connector='OR'), name='inventory_movement_has_location'),
        ),
        migrations.AddConstraint(
            model_name='stockmovement',
            constraint=models.CheckConstraint(check=models.Q(('source__isnull', True), ('destination__isnull', True), models.Q(('source', models.F('destination')), _negated=True), _connector='OR'), name='inventory_movement_distinct_locations'),
        ),
        migrations.AddConstraint(
            model_name='stockbalance',
            constraint=models.UniqueConstraint(fields=('item', 'location'), name='inventory_balance_item_location_unique'),
        ),
        migrations.AddConstraint(
            model_name='stockbalance',
            constraint=models.CheckConstraint(check=models.Q(('quantity_units__gte', 0), ('quantity_units__lte', 999999999999999999)), name='inventory_balance_quantity_in_range'),
        ),
        migrations.AddConstraint(
            model_name='partsupersession',
            constraint=models.CheckConstraint(check=models.Q(('old_part', models.F('replacement')), _negated=True), name='inventory_supersession_distinct_parts'),
        ),
        migrations.AddConstraint(
            model_name='partsupersession',
            constraint=models.UniqueConstraint(fields=('old_part', 'replacement'), name='inventory_supersession_unique'),
        ),
        migrations.AddConstraint(
            model_name='partnumber',
            constraint=models.UniqueConstraint(fields=('issuer', 'namespace', 'lookup_number'), name='inventory_part_number_unique'),
        ),
        migrations.AddConstraint(
            model_name='partfitment',
            constraint=models.UniqueConstraint(fields=('part', 'machine_model', 'variant', 'engine', 'serial_from', 'serial_to'), name='inventory_part_fitment_unique'),
        ),
        migrations.AddConstraint(
            model_name='machinemodel',
            constraint=models.UniqueConstraint(fields=('manufacturer', 'name'), name='inventory_machine_model_unique'),
        ),
        migrations.AddConstraint(
            model_name='container',
            constraint=models.CheckConstraint(check=models.Q(('capacity_litres__gt', 0)), name='inventory_container_positive_capacity'),
        ),
    ]
