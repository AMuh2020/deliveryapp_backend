import logging
from asgiref.sync import sync_to_async
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from channels.auth import AuthMiddlewareStack

logger = logging.getLogger(__name__)
User = get_user_model()

async def get_user_from_token(token_string):
    """
    Authenticate a user via DRF Token.
    """
    try:
        # Offload DB query to sync thread
        token = await sync_to_async(Token.objects.select_related('user').get)(key=token_string)
        user = token.user
        if user.is_active:
            return user
    except Token.DoesNotExist:
        logger.debug(f"Auth failed: Token {token_string[:10]}... not found.")
    except Exception as e:
        logger.error(f"Unexpected error in token auth: {e}")
    
    return AnonymousUser()

class TokenAuthMiddleware:
    """
    Custom middleware to handle Token-based authentication for WebSockets.
    Expects 'Authorization: Token <key>' header.
    """
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        headers = dict(scope.get('headers', {}))
        auth_header = headers.get(b'authorization', b'').decode('utf-8')

        user = AnonymousUser()

        if auth_header:
            try:
                parts = auth_header.split()
                if len(parts) == 2 and parts[0].lower() == 'token':
                    token_string = parts[1]
                    user = await get_user_from_token(token_string)
                else:
                    logger.debug(f"Invalid auth header format: {auth_header}")
            except Exception as e:
                logger.error(f"Error parsing auth header: {e}")

        # Inject user into scope
        scope['user'] = user
        scope['auth'] = user

        return await self.app(scope, receive, send)

def TokenAuthMiddlewareStack(inner):
    """Helper to wrap middleware with Channels' standard AuthMiddlewareStack."""
    return TokenAuthMiddleware(AuthMiddlewareStack(inner))
