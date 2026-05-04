from django.urls import path
from .views import *

urlpatterns = [
    path('', home, name='home'),

    path('machines/', MachineListView.as_view(), name='machine_list'),
    path('machines/new/', MachineCreateView.as_view()),

    path('fields/', FieldListView.as_view(), name='field_list'),
    path('fields/new/', FieldCreateView.as_view()),

    path('fuel/', FuelEventListView.as_view(), name='fuel_list'),
    path('fuel/new/', FuelEventCreateView.as_view()),

    path('work/', WorkEventListView.as_view(), name='work_list'),
    path('work/new/', WorkEventCreateView.as_view()),

    path('input/', InputEventListView.as_view(), name='input_list'),
    path('input/new/', InputEventCreateView.as_view()),

    path('harvest/', HarvestEventListView.as_view(), name='harvest_list'),
    path('harvest/new/', HarvestEventCreateView.as_view()),
]