from django.urls import path

from . import views

read_patterns = [
    path("", views.index, name="index"),
    path('temps/chart', views.line_chart, name='line_chart'),
    path('temps/chartJSON', views.line_chart_json, name='line_chart_json'),
]

urlpatterns = read_patterns + [
    path("temps/api/", views.api, name="api"),
    path("temps/fuel/", views.fuel_api, name="fuel_api"),
]
