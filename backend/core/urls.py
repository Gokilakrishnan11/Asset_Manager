from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AssetViewSet,
    InventoryItemViewSet,
    AssignmentViewSet,
    RepairTicketViewSet,
    DashboardViewSet
)

# Create router and register viewsets
router = DefaultRouter()
router.register(r'assets', AssetViewSet, basename='asset')
router.register(r'inventory', InventoryItemViewSet, basename='inventory')
router.register(r'assignments', AssignmentViewSet, basename='assignment')
router.register(r'tickets', RepairTicketViewSet, basename='ticket')
router.register(r'dashboard', DashboardViewSet, basename='dashboard')

urlpatterns = [
    path('', include(router.urls)),
]