from django.urls import path

from . import views


read_patterns = [path('', views.inventory_index, name='inventory_index')]

urlpatterns = read_patterns + [
    path('items/new/', views.StockItemCreateView.as_view(), name='stock_item_create'),
    path('locations/new/', views.StockLocationCreateView.as_view(), name='stock_location_create'),
    path('receive/', views.StockMovementCreateView.as_view(operation='receive'), name='stock_receive'),
    path('withdraw/', views.StockMovementCreateView.as_view(operation='withdraw'), name='stock_withdraw'),
    path('transfer/', views.StockMovementCreateView.as_view(operation='transfer'), name='stock_transfer'),
]
