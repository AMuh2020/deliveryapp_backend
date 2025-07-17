# your_project_name/middleware.py
# ... (other existing imports) ...

from asgiref.sync import sync_to_async # <--- Make sure this is imported!
from django.contrib.auth.models import AnonymousUser
from django.contrib.auth import get_user_model

# NEW IMPORT for DRF TokenAuthentication
from rest_framework.authtoken.models import Token # <--- Import the Token model

User = get_user_model()

# CHANGE THIS FUNCTION:
# 1. It's already 'async def' from our last step (good!).
# 2. Add 'await sync_to_async(...)' for the Token.objects.get() call.
async def get_user_from_token(token_string):
    print(f"DEBUG: get_user_from_token (async) called with token_string: {token_string[:10]}...")
    try:
        # For DRF TokenAuthentication, the token string IS the key
        # We need to explicitly offload this database query
        token = await sync_to_async(Token.objects.select_related('user').get)(key=token_string)
        user = token.user
        print(f"DEBUG: DRF Token successfully authenticated user: {user.username} (ID: {user.id})")
        return user
    except Token.DoesNotExist: # Specific exception for TokenAuth
        print(f"DEBUG: DRF Token authentication failed: Token does not exist for '{token_string[:10]}...'")
        return AnonymousUser()
    except Exception as e:
        # Catch any other unexpected errors during the process
        print(f"DEBUG: Unexpected error in get_user_from_token (DRF Token): {e}")
        return AnonymousUser()


class TokenAuthMiddleware:
    # ... (the rest of this class remains the same as our previous update) ...
    def __init__(self, app):
        self.app = app
        print("DEBUG: TokenAuthMiddleware initialized.")

    async def __call__(self, scope, receive, send):
        # print("DEBUG: TokenAuthMiddleware __call__ entered.")
        headers = dict(scope['headers'])
        auth_header = headers.get(b'authorization', b'').decode('utf-8')

        initial_user = scope.get('user', AnonymousUser())
        # print(f"DEBUG: Initial user in scope before custom auth: {initial_user}")

        user = AnonymousUser()

        if auth_header:
            # print(f"DEBUG: Authorization header found: {auth_header}")
            try:
                token_type, token_string = auth_header.split(' ', 1)
                print(f"DEBUG: Token Type: {token_type}, Token String (first 10): {token_string[:10]}...")

                # The 'Token' type is standard for DRF TokenAuthentication
                if token_type.lower() == 'token': # Now specifically check for 'token' type
                    user = await get_user_from_token(token_string)
                    print(f"DEBUG: get_user_from_token returned user: {user.username if user.is_authenticated else 'Anonymous'}")
                else:
                    print(f"DEBUG: Unknown token type: {token_type}. Expected 'Token'.")
            except ValueError:
                print("DEBUG: Invalid Authorization header format (missing space or token part).")
                pass
            except Exception as e:
                print(f"DEBUG: Unexpected error in TokenAuthMiddleware during header processing: {e}")
                pass
        else:
            print("DEBUG: No Authorization header found.")


        scope['user'] = user
        scope['auth'] = user

        print(f"DEBUG: User in scope after custom auth: {scope['user'].username if scope['user'].is_authenticated else 'Anonymous'}")
        # print("DEBUG: TokenAuthMiddleware __call__ exiting.")
        return await self.app(scope, receive, send)

# This helper function is correct for chaining your custom middleware with AuthMiddlewareStack.
def TokenAuthMiddlewareStack(inner):
    from channels.auth import AuthMiddlewareStack
    return TokenAuthMiddleware(AuthMiddlewareStack(inner))