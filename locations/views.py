from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from .models import Address
from .serializers import AddressSerializer
from rest_framework.response import Response


class AddressView(generics.GenericAPIView):
    queryset = Address.objects.all()
    serializer_class = AddressSerializer

    def get(self, request, *args, **kwargs):
        # Retrieve all addresses for the authenticated user
        addresses = self.get_queryset()
        serializer = self.get_serializer(addresses, many=True)
        return Response(serializer.data)
        
    def post(self, request, *args, **kwargs):
        # Create a new address for the authenticated user
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = serializer.save(user=request.user)
        return Response(self.get_serializer(address).data, status=status.HTTP_201_CREATED)


# TODO: Remove this as its no longer needed
class AddressManagementView(generics.GenericAPIView):
    """
    API for address management - delete user addresses
    """
    permission_classes = [IsAuthenticated]
    serializer_class = AddressSerializer

    def delete(self, request, address_id, *args, **kwargs):
        """
        Delete a specific address belonging to the authenticated user
        """
        user = request.user
        
        if not user.is_authenticated:
            return Response({'detail': 'User not authenticated'}, status=status.HTTP_401_UNAUTHORIZED)
        
        try:
            # Get the address belonging to the user
            address = Address.objects.get(id=address_id, user=user)
        except Address.DoesNotExist:
            return Response({'message': 'Address not found or does not belong to you'}, status=status.HTTP_404_NOT_FOUND)
        
        # Check if this is the default address and if user has other addresses
        if address.is_default:
            other_addresses = Address.objects.filter(user=user).exclude(id=address_id)
            if other_addresses.exists():
                # Set another address as default before deleting this one
                other_addresses.first().is_default = True
                other_addresses.first().save()
        
        # Store address info for response
        address_info = {
            'id': address.id,
            'address_name': address.address_name,
            'street_address': address.street_address,
            'city': address.city,
            'state': address.state
        }
        
        # Delete the address
        address.delete()
        
        return Response({
            'message': 'Address deleted successfully',
            'deleted_address': address_info
        }, status=status.HTTP_200_OK)