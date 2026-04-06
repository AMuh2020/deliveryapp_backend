"""
URL configuration for delivery_app project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from .views import GetCsrfToken

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api-auth/', include('rest_framework.urls')),  # For browsable API authentication
    path('api/users/', include('users.urls')),  # User-related endpoints
    path('api/businesses/', include('businesses.urls')),  # Business-related endpoints
    path('api/catalog/', include('catalog.urls')),  # Catalog-related endpoints
    # path('api/', include('restaurants.urls')),  # Legacy Restaurant-related endpoints
    path('api/', include('orders.urls')),  # Order-related endpoints
    # path('api/', include('locations.urls')),  # Location-related endpoints
    path('api/', include('transactions.urls')),  # Transaction-related endpoints
    path('api/', include('locations.urls')),  # Location-related endpoints
    path('api/', include('discounts.urls')),  # Discount-related endpoints
    path('api/get-csrf-token/', GetCsrfToken.as_view(), name='get_csrf_token'),  # CSRF token endpoint
]
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)