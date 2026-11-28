import json

from django.conf import settings
from django.core.paginator import Paginator
from django.forms import FloatField
from django.http import HttpResponseNotAllowed, JsonResponse
from django.middleware.csrf import get_token
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, ListView, UpdateView

from .forms import DryingEventForm
from .models import DryingEvent


PAGE_SIZE = 25


class DryingEventListView(ListView):
    model = DryingEvent
    context_object_name = 'drying_events'
    template_name = 'temps/drying_events.html'
    paginate_by = PAGE_SIZE


class DryingEventCreateView(CreateView):
    model = DryingEvent
    form_class = DryingEventForm
    template_name = 'form.html'
    success_url = reverse_lazy('drying_event_list')
    extra_context = {'page_title': _('Add drying event'), 'back_url': success_url}


class DryingEventUpdateView(UpdateView):
    model = DryingEvent
    form_class = DryingEventForm
    template_name = 'form.html'
    success_url = reverse_lazy('drying_event_list')
    extra_context = {'page_title': _('Edit drying event'), 'back_url': success_url}


def serialize_event(event):
    data = {field: getattr(event, field) for field in DryingEventForm.Meta.fields}
    data.update(
        id=event.pk,
        start_time=event.start_time.isoformat(),
        end_time=event.end_time.isoformat() if event.end_time is not None else None,
        ambient_temp_start=event.ambient_temp_start,
        ambient_temp_end=event.ambient_temp_end,
        duration_seconds=event.duration_seconds,
    )
    return data


def save_event(request, event=None):
    if request.content_type != 'application/json':
        return JsonResponse({'error': 'Expected application/json.'}, status=415)
    try:
        data = json.loads(request.body, parse_int=float)
    except (ValueError, RecursionError):
        return JsonResponse({'error': 'Invalid JSON.'}, status=400)
    if not isinstance(data, dict):
        return JsonResponse({'error': 'Expected a JSON object.'}, status=400)

    form = DryingEventForm(data, instance=event)
    if data.keys() - form.fields.keys():
        return JsonResponse({'error': 'Unknown drying event field.'}, status=400)
    for name, value in data.items():
        allowed_types = (int, float) if isinstance(form.fields[name], FloatField) else (str,)
        if value is not None and type(value) not in allowed_types:
            return JsonResponse({'error': f'Invalid JSON value for {name}.'}, status=400)
    if not form.is_valid():
        return JsonResponse({'errors': form.errors.get_json_data()}, status=400)

    saved_event = form.save()
    response = JsonResponse(serialize_event(saved_event), status=200 if event is not None else 201)
    if event is None:
        response['Location'] = reverse('drying_event_api', args=[saved_event.pk])
    return response


def drying_events_api(request):
    if request.method in ('GET', 'HEAD'):
        if not settings.DEMO_MODE:
            get_token(request)
        page = Paginator(DryingEvent.objects.all(), PAGE_SIZE).get_page(request.GET.get('page'))
        return JsonResponse({
            'page': page.number,
            'num_pages': page.paginator.num_pages,
            'count': page.paginator.count,
            'results': [serialize_event(event) for event in page],
        })
    if settings.DEMO_MODE:
        return HttpResponseNotAllowed(['GET', 'HEAD'])
    if request.method == 'POST':
        return save_event(request)
    return HttpResponseNotAllowed(['GET', 'HEAD', 'POST'])


def drying_event_api(request, pk):
    methods = ['GET', 'HEAD']
    if not settings.DEMO_MODE:
        methods.append('PUT')
    if request.method not in methods:
        return HttpResponseNotAllowed(methods)

    event = DryingEvent.objects.filter(pk=pk).first()
    if event is None:
        return JsonResponse({'error': 'Drying event not found.'}, status=404)
    if request.method == 'PUT':
        return save_event(request, event)
    return JsonResponse(serialize_event(event))
