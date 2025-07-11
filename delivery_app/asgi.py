"""
ASGI config for delivery_app project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/5.2/howto/deployment/asgi/
"""

import os
import django


from django.core.asgi import get_asgi_application

application = get_asgi_application()

from channels.routing import ProtocolTypeRouter, URLRouter

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'delivery_app.settings')

# django.setup()
from locations.routing import websocket_urlpatterns
# from channels.auth import AuthMiddlewareStack
from locations.middleware import TokenAuthMiddlewareStack  # Custom middleware for token authentication

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": TokenAuthMiddlewareStack( # Apply authentication middleware
        URLRouter(
            websocket_urlpatterns
        )
    ),
    # "websocket": URLRouter(
    #     websocket_urlpatterns
    # )
})
