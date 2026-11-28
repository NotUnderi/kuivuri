from django.urls import path

from . import drying_events, views

read_patterns = [
    path("", views.index, name="index"),
    path('drying-events/', drying_events.DryingEventListView.as_view(), name='drying_event_list'),
    path('api/drying-events/', drying_events.drying_events_api, name='drying_events_api'),
    path('api/drying-events/<int:pk>/', drying_events.drying_event_api, name='drying_event_api'),
    path('temps/chart', views.line_chart, name='line_chart'),
    path('temps/chartJSON', views.line_chart_json, name='line_chart_json'),
]

urlpatterns = read_patterns + [
    path('drying-events/new/', drying_events.DryingEventCreateView.as_view(), name='drying_event_create'),
    path('drying-events/<int:pk>/edit/', drying_events.DryingEventUpdateView.as_view(), name='drying_event_edit'),
    path("temps/api/", views.api, name="api"),
    path("temps/fuel/", views.fuel_api, name="fuel_api"),
]
