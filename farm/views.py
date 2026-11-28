from django.shortcuts import render

from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView


from django.db.models import Sum, F, FloatField, ExpressionWrapper, Value
from django.db.models.functions import Coalesce
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


from .models import Machine, Field, FuelEvent, WorkEvent, InputEvent, HarvestEvent
from .forms import (
    MachineForm, FieldForm, FuelEventForm,
    WorkEventForm, InputEventForm, HarvestEventForm
)


def home(request):
    current_year = timezone.now().year
    try:
        year = int(request.GET.get('year', current_year))
        if not 1 <= year <= 9999:
            year = current_year
    except (TypeError, ValueError):
        year = current_year

    fuel_qs = FuelEvent.objects.filter(time__year=year)
    work_qs = WorkEvent.objects.filter(time__year=year)
    input_qs = InputEvent.objects.filter(time__year=year)
    harvest_qs = HarvestEvent.objects.filter(time__year=year)

    machines = Machine.objects.all()
    initial_fuel = machines.first().tank_size if machines.exists() else None

    event_tons_expr = ExpressionWrapper(
        Coalesce(F('grain_amount'), Value(0.0)) * Coalesce(F('grain_weight'), Value(0.0)) / Value(100.0),
        output_field=FloatField(),
    )

    fuel_events = fuel_qs.order_by('-time')[:50]
    work_events = work_qs.order_by('-time')[:50]
    input_events = input_qs.order_by('-time')[:50]
    harvest_events = harvest_qs.annotate(event_tons=event_tons_expr).order_by('-time')[:50]

    # -------------------------
    # BASIC STATISTICS
    # -------------------------

    total_fuel = fuel_qs.aggregate(total=Sum('fuel_amount'))['total'] or 0
    total_engine_hours = work_qs.aggregate(total=Sum('engine_hours'))['total'] or 0
    fuel_per_hour = (total_fuel / total_engine_hours) if total_engine_hours > 0 else 0
    fuel_event_count = fuel_qs.count()

    fuel_by_machine = (
        fuel_qs.values('machine__name')
        .annotate(total=Sum('fuel_amount'))
        .order_by('-total')
    )

    total_harvest = harvest_qs.aggregate(total=Sum(event_tons_expr))['total'] or 0
    total_fertilizer = input_qs.aggregate(total=Sum('fertilizer_amount'))['total'] or 0
    total_seed = input_qs.aggregate(total=Sum('seed_amount'))['total'] or 0

    field_yields_qs = (
        harvest_qs.values('field__name', 'field__area_ha')
        .annotate(total_tons=Sum(event_tons_expr))
        .order_by('-total_tons')
    )
    field_yields = [
        {
            'name': item['field__name'],
            'total_tons': item['total_tons'] or 0,
            'yield_t_per_ha': ((item['total_tons'] or 0) / item['field__area_ha']) if item['field__area_ha'] else 0,
        }
        for item in field_yields_qs
    ]

    machine_fuel_hours = (
        work_qs.values('machine__name')
        .annotate(fuel_hours=Sum('engine_hours'))
        .order_by('-fuel_hours')
    )

    context = {
        'selected_year': year,
        'years': sorted(set(range(2022, current_year + 1)) | {year}),
        'fuel_form': FuelEventForm(
            auto_id='fuel_%s', initial={'fuel_amount': initial_fuel} if initial_fuel is not None else None,
        ),
        'work_form': WorkEventForm(auto_id='work_%s'),
        'input_form': InputEventForm(auto_id='input_%s'),
        'harvest_form': HarvestEventForm(auto_id='harvest_%s'),
        'machine_tanks': dict(machines.values_list('pk', 'tank_size')),

        'fuel_events': fuel_events,
        'work_events': work_events,
        'input_events': input_events,
        'harvest_events': harvest_events,

        'total_fuel': total_fuel,
        'total_engine_hours': total_engine_hours,
        'fuel_per_hour': fuel_per_hour,
        'fuel_event_count': fuel_event_count,
        'fuel_by_machine': fuel_by_machine,
        'total_harvest': total_harvest,
        'total_fertilizer': total_fertilizer,
        'total_seed': total_seed,
        'field_yields': field_yields,
        'machine_fuel_hours': machine_fuel_hours,
    }

    return render(request, 'home.html', context)


################################################# MACHINE
class MachineListView(ListView):
    model = Machine
    template_name = "machine_list.html"


class MachineCreateView(CreateView):
    model = Machine
    form_class = MachineForm
    success_url = reverse_lazy('machine_list')
    template_name = "form.html"
    extra_context = {'page_title': _('Add vehicle'), 'back_url': success_url}



################################################# FIELD
class FieldListView(ListView):
    model = Field
    template_name = "field_list.html"


class FieldCreateView(CreateView):
    model = Field
    form_class = FieldForm
    success_url = reverse_lazy('field_list')
    template_name = "form.html"



################################################# FUEL_EVENT
class FuelEventCreateView(CreateView):
    model = FuelEvent
    form_class = FuelEventForm
    success_url = reverse_lazy('fuel_list')
    template_name = "form.html"


class FuelEventListView(ListView):
    model = FuelEvent
    template_name = "fuel_list.html"




################################################# WORK EVENT
class WorkEventCreateView(CreateView):
    model = WorkEvent
    form_class = WorkEventForm
    success_url = reverse_lazy('work_list')
    template_name = "form.html"


class WorkEventListView(ListView):
    model = WorkEvent
    template_name = "work_list.html"



################################################# INOPUT
class InputEventCreateView(CreateView):
    model = InputEvent
    form_class = InputEventForm
    success_url = reverse_lazy('input_list')
    template_name = "form.html"


class InputEventListView(ListView):
    model = InputEvent
    template_name = "input_list.html"



################################################# HARVEST
class HarvestEventCreateView(CreateView):
    model = HarvestEvent
    form_class = HarvestEventForm
    success_url = reverse_lazy('harvest_list')
    template_name = "form.html"


class HarvestEventListView(ListView):
    model = HarvestEvent
    template_name = "harvest_list.html"

