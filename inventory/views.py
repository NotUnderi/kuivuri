from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import render
from django.urls import reverse_lazy
from django.utils.translation import gettext as _, gettext_lazy
from django.views.decorators.http import require_safe
from django.views.generic import FormView

from .forms import StockItemForm, StockLocationForm, StockMovementForm
from .models import Container, StockBalance, StockItem, StockLocation, StockMovement
from .services import InsufficientInventory, post_stock_movement


@require_safe
def inventory_index(request):
    return render(request, 'inventory/index.html', {
        'balances': StockBalance.objects.select_related('item', 'location').order_by('item__name', 'location__name'),
        'movements': StockMovement.objects.select_related('item', 'source', 'destination').order_by('-occurred_at', '-pk')[:20],
        'items': StockItem.objects.order_by('name'),
        'locations': StockLocation.objects.select_related('container').order_by('name'),
    })


class InventoryFormView(FormView):
    template_name = 'form.html'
    success_url = reverse_lazy('inventory_index')
    extra_context = {'back_url': success_url}


class StockItemCreateView(InventoryFormView):
    form_class = StockItemForm
    extra_context = {**InventoryFormView.extra_context, 'page_title': gettext_lazy('Add stock item')}

    def form_valid(self, form):
        form.save()
        messages.success(self.request, _('Stock item added.'))
        return super().form_valid(form)


class StockLocationCreateView(InventoryFormView):
    form_class = StockLocationForm
    extra_context = {**InventoryFormView.extra_context, 'page_title': gettext_lazy('Add location')}

    @transaction.atomic
    def form_valid(self, form):
        location = form.save()
        capacity = form.cleaned_data['capacity_litres']
        if capacity is not None:
            Container.objects.create(location=location, capacity_litres=capacity)
        messages.success(self.request, _('Stock location added.'))
        return super().form_valid(form)


class StockMovementCreateView(InventoryFormView):
    form_class = StockMovementForm
    operation = None

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), 'operation': self.operation}

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs, page_title={
            'receive': _('Receive stock'), 'withdraw': _('Withdraw stock'), 'transfer': _('Transfer stock'),
        }[self.operation])

    def form_valid(self, form):
        try:
            post_stock_movement(**form.cleaned_data)
        except InsufficientInventory:
            form.add_error('quantity', _('There is insufficient stock at the source location.'))
            return self.form_invalid(form)
        except ValidationError:
            form.add_error('quantity', _('The resulting stock balance is too large.'))
            return self.form_invalid(form)
        messages.success(self.request, _('Stock movement recorded.'))
        return super().form_valid(form)
