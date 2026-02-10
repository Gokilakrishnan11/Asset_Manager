from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from django.db.models import Q, Count
from .models import Asset, InventoryItem, Assignment, RepairTicket
from .serializers import (
    AssetSerializer, 
    InventoryItemSerializer, 
    AssignmentSerializer, 
    RepairTicketSerializer,
    DashboardStatsSerializer
)


class AssetViewSet(viewsets.ModelViewSet):
    """
    ViewSet for Asset CRUD operations
    Endpoints:
    - GET /api/assets/ - List all assets
    - POST /api/assets/ - Create new asset
    - GET /api/assets/{id}/ - Retrieve specific asset
    - PUT/PATCH /api/assets/{id}/ - Update asset
    - DELETE /api/assets/{id}/ - Delete asset
    """
    queryset = Asset.objects.all()
    serializer_class = AssetSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Filter assets by query parameters"""
        queryset = Asset.objects.all()
        
        # Search by name or serial number
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | 
                Q(serial_number__icontains=search) |
                Q(asset_type__icontains=search)
            )
        
        # Filter by status
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Filter by type
        type_filter = self.request.query_params.get('type', None)
        if type_filter:
            queryset = queryset.filter(asset_type=type_filter)
        
        return queryset.order_by('-created_at')
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get asset statistics"""
        total = Asset.objects.count()
        by_status = Asset.objects.values('status').annotate(count=Count('id'))
        by_type = Asset.objects.values('asset_type').annotate(count=Count('id'))
        
        return Response({
            'total': total,
            'by_status': list(by_status),
            'by_type': list(by_type)
        })


class InventoryItemViewSet(viewsets.ModelViewSet):
    """
    ViewSet for InventoryItem CRUD operations
    """
    queryset = InventoryItem.objects.all()
    serializer_class = InventoryItemSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Filter inventory items"""
        queryset = InventoryItem.objects.all()
        
        # Filter low stock items
        low_stock = self.request.query_params.get('low_stock', None)
        if low_stock == 'true':
            # Filter items where quantity <= threshold
            queryset = queryset.extra(where=['quantity <= threshold'])
        
        # Search by item type
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(item_type__icontains=search)
        
        return queryset.order_by('item_type')
    
    @action(detail=False, methods=['get'])
    def low_stock_alert(self, request):
        """Get items with low stock"""
        low_stock_items = InventoryItem.objects.extra(
            where=['quantity <= threshold']
        )
        serializer = self.get_serializer(low_stock_items, many=True)
        return Response({
            'count': low_stock_items.count(),
            'items': serializer.data
        })
    
    @action(detail=True, methods=['post'])
    def restock(self, request, pk=None):
        """Add stock to an inventory item"""
        item = self.get_object()
        quantity = request.data.get('quantity', 0)
        
        try:
            quantity = int(quantity)
            if quantity <= 0:
                return Response(
                    {'error': 'Quantity must be positive'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            
            item.quantity += quantity
            item.save()
            
            serializer = self.get_serializer(item)
            return Response({
                'message': f'Added {quantity} units successfully',
                'item': serializer.data
            })
        except ValueError:
            return Response(
                {'error': 'Invalid quantity'},
                status=status.HTTP_400_BAD_REQUEST
            )


class AssignmentViewSet(viewsets.ModelViewSet):
    """
    ViewSet for Assignment CRUD operations
    """
    queryset = Assignment.objects.all()
    serializer_class = AssignmentSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Filter assignments"""
        queryset = Assignment.objects.select_related('asset', 'employee')
        
        # Filter by employee
        employee_id = self.request.query_params.get('employee', None)
        if employee_id:
            queryset = queryset.filter(employee_id=employee_id)
        
        # Filter active assignments only
        active_only = self.request.query_params.get('active', None)
        if active_only == 'true':
            queryset = queryset.filter(date_returned__isnull=True)
        
        return queryset.order_by('-date_assigned')
    
    @action(detail=True, methods=['post'])
    def return_asset(self, request, pk=None):
        """Mark an assignment as returned"""
        from datetime import date
        
        assignment = self.get_object()
        
        if assignment.date_returned:
            return Response(
                {'error': 'Asset already returned'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        assignment.date_returned = date.today()
        assignment.save()
        
        # Update asset status to available
        asset = assignment.asset
        asset.status = 'available'
        asset.save()
        
        serializer = self.get_serializer(assignment)
        return Response({
            'message': 'Asset returned successfully',
            'assignment': serializer.data
        })


class RepairTicketViewSet(viewsets.ModelViewSet):
    """
    ViewSet for RepairTicket CRUD operations
    """
    queryset = RepairTicket.objects.all()
    serializer_class = RepairTicketSerializer
    permission_classes = [IsAuthenticated]
    
    def get_queryset(self):
        """Filter repair tickets"""
        queryset = RepairTicket.objects.select_related('asset', 'reported_by')
        
        # Filter by status
        status_filter = self.request.query_params.get('status', None)
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        
        # Filter by priority
        priority_filter = self.request.query_params.get('priority', None)
        if priority_filter:
            queryset = queryset.filter(priority=priority_filter)
        
        # Search
        search = self.request.query_params.get('search', None)
        if search:
            queryset = queryset.filter(
                Q(issue__icontains=search) |
                Q(asset__name__icontains=search) |
                Q(technician__icontains=search)
            )
        
        return queryset.order_by('-created_at')
    
    @action(detail=True, methods=['post'])
    def resolve(self, request, pk=None):
        """Mark ticket as resolved"""
        from datetime import datetime
        
        ticket = self.get_object()
        
        if ticket.status == 'resolved':
            return Response(
                {'error': 'Ticket already resolved'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        ticket.status = 'resolved'
        ticket.resolved_at = datetime.now()
        ticket.resolution_notes = request.data.get('notes', '')
        ticket.save()
        
        # Update asset status back to available
        asset = ticket.asset
        if asset.status == 'maintenance':
            asset.status = 'available'
            asset.save()
        
        serializer = self.get_serializer(ticket)
        return Response({
            'message': 'Ticket resolved successfully',
            'ticket': serializer.data
        })
    
    @action(detail=False, methods=['get'])
    def statistics(self, request):
        """Get ticket statistics"""
        by_status = RepairTicket.objects.values('status').annotate(count=Count('id'))
        by_priority = RepairTicket.objects.values('priority').annotate(count=Count('id'))
        
        return Response({
            'total': RepairTicket.objects.count(),
            'by_status': list(by_status),
            'by_priority': list(by_priority)
        })


class DashboardViewSet(viewsets.ViewSet):
    """
    ViewSet for dashboard statistics
    """
    permission_classes = [IsAuthenticated]
    
    @action(detail=False, methods=['get'])
    def stats(self, request):
        """Get dashboard statistics"""
        
        # Asset stats
        total_assets = Asset.objects.count()
        assigned_assets = Asset.objects.filter(status='assigned').count()
        available_assets = Asset.objects.filter(status='available').count()
        maintenance_assets = Asset.objects.filter(status='maintenance').count()
        
        # Inventory stats
        total_inventory = InventoryItem.objects.count()
        low_stock = InventoryItem.objects.extra(where=['quantity <= threshold']).count()
        
        # Ticket stats
        open_tickets = RepairTicket.objects.filter(status='open').count()
        in_progress_tickets = RepairTicket.objects.filter(status='in_progress').count()
        resolved_tickets = RepairTicket.objects.filter(status='resolved').count()
        
        data = {
            'total_assets': total_assets,
            'assigned_assets': assigned_assets,
            'available_assets': available_assets,
            'maintenance_assets': maintenance_assets,
            'total_inventory_items': total_inventory,
            'low_stock_items': low_stock,
            'open_tickets': open_tickets,
            'in_progress_tickets': in_progress_tickets,
            'resolved_tickets': resolved_tickets,
        }
        
        serializer = DashboardStatsSerializer(data)
        return Response(serializer.data)