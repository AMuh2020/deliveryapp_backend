# your_app_name/routing.py
from django.urls import re_path

from .consumers import DriverConsumer

websocket_urlpatterns = [
    re_path(r'^ws/driver/$', DriverConsumer.as_asgi()),
]