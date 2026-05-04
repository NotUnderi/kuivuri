from django.urls import path

from . import views

urlpatterns = [
    path("", views.index, name="index"),
    path('temps/chart', views.line_chart, name='line_chart'),
    path('temps/chartJSON', views.line_chart_json, name='line_chart_json'),
    path("temps/api/", views.api, name="api"),
]
