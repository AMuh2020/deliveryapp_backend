from rest_framework import viewsets, permissions
from .models import Business
from .serializers import BusinessSerializer

class BusinessViewSet(viewsets.ModelViewSet):
    queryset = Business.objects.all()
    serializer_class = BusinessSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        queryset = super().get_queryset()
        business_type = self.request.query_params.get('type')
        if business_type:
            queryset = queryset.filter(business_type__iexact=business_type)
        return queryset
