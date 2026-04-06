from django.urls import re_path
from .consumers.driver import DriverConsumer
from .consumers.customer import CustomerConsumer
from .consumers.business import BusinessConsumer

websocket_urlpatterns = [
    re_path(r'ws/driver/$', DriverConsumer.as_asgi()),
    re_path(r'ws/customer/$', CustomerConsumer.as_asgi()),
    re_path(r'ws/customer/(?P<order_id>\w+)/$', CustomerConsumer.as_asgi()),
    re_path(r'ws/business/(?P<business_id>\w+)/$', BusinessConsumer.as_asgi()),
]
