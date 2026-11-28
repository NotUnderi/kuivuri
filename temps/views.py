import datetime
import hashlib
import hmac
import time

from decouple import AutoConfig
from django.db.models import F, Window
from django.db.models.functions import RowNumber
from django.http import JsonResponse
from django.shortcuts import render
from django.utils.translation import gettext as _
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import TemplateView

from .models import FuelReport, Temperature


LITERS_PER_PULSE = 0.00125


def index(request):
    sources = Temperature.objects.values_list('source', flat=True).distinct()
    latest_temps = {}
    for source in sources:
        latest_temp = Temperature.objects.filter(source=source).order_by('-time').first()
        if latest_temp:
            latest_temps[source] = latest_temp

    return render(request, 'index.html', {'latest_temps': latest_temps})


def _signed_report_error(timestamp, client_hash, payload):
    try:
        ts = int(timestamp)
    except ValueError:
        return JsonResponse({"status": "error", "message": "Invalid timestamp"}, status=400)
    now = time.time()
    if not now - 120 <= ts <= now + 120:
        return JsonResponse({"status": "error", "message": "Timestamp expired"}, status=403)

    expected = hmac.new(
        AutoConfig(search_path=".")("API_SECRET").encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(expected.encode('ascii'), client_hash.encode()):
        return JsonResponse({"status": "error", "message": "Invalid signature"}, status=403)


@csrf_exempt
def api(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=405)

    temp = request.POST.get("temp")
    humidity = request.POST.get("humidity")
    source = request.POST.get("source")
    timestamp = request.POST.get("timestamp")
    client_hash = request.POST.get("hash")

    if not all([temp, humidity, source, timestamp, client_hash]):
        return JsonResponse({"status": "error", "message": "Missing fields"}, status=400)

    error = _signed_report_error(timestamp, client_hash, f"{temp}:{humidity}:{source}:{timestamp}")
    if error is not None:
        return error

    Temperature.objects.create(
        temp=float(temp),
        humidity=float(humidity),
        time=datetime.datetime.now(),
        source=source
    )

    return JsonResponse({"status": "success"})


@csrf_exempt
def fuel_api(request):
    if request.method != "POST":
        return JsonResponse({"status": "error"}, status=405)

    count = request.POST.get("pulse_count")
    source = request.POST.get("source")
    timestamp = request.POST.get("timestamp")
    client_hash = request.POST.get("hash")
    if not all([count, source, timestamp, client_hash]):
        return JsonResponse({"status": "error", "message": "Missing fields"}, status=400)

    error = _signed_report_error(timestamp, client_hash, f"fuel:{count}:{source}:{timestamp}")
    if error is not None:
        return error

    try:
        pulse_count = int(count)
    except ValueError:
        return JsonResponse({"status": "error", "message": "Invalid pulse count"}, status=400)
    if not 0 <= pulse_count < 2**63:
        return JsonResponse({"status": "error", "message": "Invalid pulse count"}, status=400)
    if not source.strip() or len(source) > 100:
        return JsonResponse({"status": "error", "message": "Invalid source"}, status=400)

    FuelReport.objects.update_or_create(
        source=source,
        timestamp=int(timestamp),
        defaults={"pulse_count": pulse_count},
    )
    return JsonResponse({"status": "success"})


def _fuel_consumption_rates(minutes):
    now = int(time.time())
    reports = (
        FuelReport.objects.filter(timestamp__range=(now - minutes * 60, now))
        .annotate(
            recency=Window(
                expression=RowNumber(),
                partition_by=F('source'),
                order_by=F('timestamp').desc(),
            )
        )
        .filter(recency__lte=2)
        .order_by('source', '-timestamp')
    )

    latest_by_source = {}
    rates = {}
    for report in reports:
        latest = latest_by_source.get(report.source)
        if latest is None:
            latest_by_source[report.source] = report
            continue

        pulses = latest.pulse_count - report.pulse_count
        if pulses >= 0:
            elapsed_seconds = latest.timestamp - report.timestamp
            rates[report.source] = pulses * LITERS_PER_PULSE * 3600 / elapsed_seconds
    return rates


line_chart = TemplateView.as_view(template_name='linechart.html')

def line_chart_json(request):
    data_type = request.GET.get('type', 'temperature')
    try:
        minutes = int(request.GET.get('minutes', 480))
    except ValueError:
        minutes = 480
    minutes = min(max(minutes, 1), 480)
    
    data = {
        'labels': [],           #X axis : timestamps
        'datasets': []          #Y axis : data
    }
    rates = _fuel_consumption_rates(minutes)
    if rates:
        data['fuel_consumption_l_per_hour'] = rates
    
    now = datetime.datetime.now()
    cutoff = now - datetime.timedelta(minutes=minutes)
    
    temperatures = Temperature.objects.filter(
        time__gte=cutoff,
        time__isnull=False
    ).values('source', 'temp', 'humidity', 'time').order_by('time')
    
    source_data = {}
    for temp in temperatures:
        source = temp['source']
        if source not in source_data:
            source_data[source] = []
        source_data[source].append(temp)
    
    # Return empty data if no records found
    if not source_data:
        return JsonResponse(data)

    color_palette = [
        'rgba(75, 192, 192, 1)',   # Teal
        'rgba(192, 75, 75, 1)',    # Red
        'rgba(75, 192, 75, 1)',    # Green
        'rgba(192, 192, 75, 1)',   # Yellow
        'rgba(192, 75, 192, 1)',   # Magenta
        'rgba(75, 75, 192, 1)',    # Blue
        'rgba(192, 128, 75, 1)',   # Orange
        'rgba(128, 75, 192, 1)',   # Purple
        'rgba(75, 128, 192, 1)',   # Light Blue
        'rgba(192, 75, 128, 1)',   # Pink
    ]
    
    sorted_sources = sorted(source_data.keys())
    source_colors = {}
    for i, source in enumerate(sorted_sources):
        source_colors[source] = color_palette[i % len(color_palette)]
    
    default_visible_source = sorted_sources[0]

    for source, records in source_data.items():        
        if data_type == 'humidity':
            key = 'humidity'
            label_suffix = _('Humidity')
        else:
            key = 'temp'
            label_suffix = _('Temperature')
        values = [r[key] for r in records]

        if not data['labels']:
            data['labels'] = [r['time'].isoformat() for r in records]
        
        dataset = {
            'label': f'{source} ({label_suffix})',
            'data': values,
            'borderColor': source_colors[source],
            'fill': False,
            'tension': 0.1,
            'hidden': source != default_visible_source
        }
        data['datasets'].append(dataset)

    return JsonResponse(data)


