from rest_framework import generics, status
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