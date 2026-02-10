from django.contrib import admin
from .models import Asset, InventoryItem, Assignment, RepairTicket

admin.site.register(Asset)
admin.site.register(InventoryItem)
admin.site.register(Assignment)
admin.site.register(RepairTicket)
