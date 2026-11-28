from django.urls import include, path

from farm.urls import read_patterns as farm_reads
from inventory.urls import read_patterns as inventory_reads
from temps.urls import read_patterns as temperature_reads


urlpatterns = [
    path('i18n/', include('django.conf.urls.i18n')),
    path('temps/', include(temperature_reads)),
    path('inventory/', include(inventory_reads)),
    path('', include(farm_reads)),
]
