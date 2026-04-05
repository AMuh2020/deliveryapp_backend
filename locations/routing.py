# locations/routing.py
from django.urls import re_path

from .consumers.driver_consumer import DriverConsumer
from .consumers.customer_consumer import CustomerConsumer

websocket_urlpatterns = [
    re_path(r'^ws/driver/$', DriverConsumer.as_asgi()),
    re_path(r'^ws/customer/(?P<order_id>\d+)/$', CustomerConsumer.as_asgi()),
]