from rest_framework import serializers
from django.contrib.auth.models import User
from .models import Asset, InventoryItem, Assignment, RepairTicket


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model"""
    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name']


class AssetSerializer(serializers.ModelSerializer):
    """Serializer for Asset model"""
    
    class Meta:
        model = Asset
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_serial_number(self, value):
        """Ensure serial number is unique"""
        if self.instance:  # Update case
            if Asset.objects.exclude(pk=self.instance.pk).filter(serial_number=value).exists():
                raise serializers.ValidationError("Serial number must be unique.")
        else:  # Create case
            if Asset.objects.filter(serial_number=value).exists():
                raise serializers.ValidationError("Serial number already exists.")
        return value


class InventoryItemSerializer(serializers.ModelSerializer):
    """Serializer for InventoryItem model"""
    is_low_stock = serializers.ReadOnlyField()
    
    class Meta:
        model = InventoryItem
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
    
    def validate_quantity(self, value):
        """Ensure quantity is not negative"""
        if value < 0:
            raise serializers.ValidationError("Quantity cannot be negative.")
        return value


class AssignmentSerializer(serializers.ModelSerializer):
    """Serializer for Assignment model"""
    asset_name = serializers.CharField(source='asset.name', read_only=True)
    employee_name = serializers.CharField(source='employee.username', read_only=True)
    asset_details = AssetSerializer(source='asset', read_only=True)
    employee_details = UserSerializer(source='employee', read_only=True)
    
    class Meta:
        model = Assignment
        fields = '__all__'
        read_only_fields = ['created_at']
    
    def validate(self, data):
        """Validate that asset is available for assignment"""
        asset = data.get('asset')
        date_returned = data.get('date_returned')
        
        # If creating new assignment (not updating)
        if not self.instance:
            # Check if asset is already assigned
            active_assignments = Assignment.objects.filter(
                asset=asset,
                date_returned__isnull=True
            )
            if active_assignments.exists():
                raise serializers.ValidationError({
                    'asset': 'This asset is already assigned to someone.'
                })
        
        # Validate dates
        date_assigned = data.get('date_assigned')
        if date_returned and date_assigned:
            if date_returned < date_assigned:
                raise serializers.ValidationError({
                    'date_returned': 'Return date cannot be before assignment date.'
                })
        
        return data


class RepairTicketSerializer(serializers.ModelSerializer):
    """Serializer for RepairTicket model"""
    asset_name = serializers.CharField(source='asset.name', read_only=True)
    reported_by_name = serializers.CharField(source='reported_by.username', read_only=True)
    asset_details = AssetSerializer(source='asset', read_only=True)
    
    class Meta:
        model = RepairTicket
        fields = '__all__'
        read_only_fields = ['created_at']


class DashboardStatsSerializer(serializers.Serializer):
    """Serializer for dashboard statistics"""
    total_assets = serializers.IntegerField()
    assigned_assets = serializers.IntegerField()
    available_assets = serializers.IntegerField()
    maintenance_assets = serializers.IntegerField()
    total_inventory_items = serializers.IntegerField()
    low_stock_items = serializers.IntegerField()
    open_tickets = serializers.IntegerField()
    in_progress_tickets = serializers.IntegerField()
    resolved_tickets = serializers.IntegerField()