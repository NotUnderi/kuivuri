from django.urls import path
from . import views

read_patterns = [
    path('', views.home, name='home'),
    path('machines/', views.MachineListView.as_view(), name='machine_list'),
    path('fields/', views.FieldListView.as_view(), name='field_list'),
    path('fuel/', views.FuelEventListView.as_view(), name='fuel_list'),
    path('work/', views.WorkEventListView.as_view(), name='work_list'),
    path('input/', views.InputEventListView.as_view(), name='input_list'),
    path('harvest/', views.HarvestEventListView.as_view(), name='harvest_list'),
]

urlpatterns = read_patterns + [
    path('machines/new/', views.MachineCreateView.as_view(), name='machine_create'),
    path('fields/new/', views.FieldCreateView.as_view(), name='field_create'),
    path('fuel/new/', views.FuelEventCreateView.as_view(), name='fuel_create'),
    path('work/new/', views.WorkEventCreateView.as_view(), name='work_create'),
    path('input/new/', views.InputEventCreateView.as_view(), name='input_create'),
    path('harvest/new/', views.HarvestEventCreateView.as_view(), name='harvest_create'),
]
