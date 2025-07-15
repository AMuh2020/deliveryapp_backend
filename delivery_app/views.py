from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator

@method_decorator(ensure_csrf_cookie, name='dispatch')
class GetCsrfToken(APIView):
    """
    A simple API endpoint to ensure the CSRF cookie is set.
    Make a GET request to this endpoint to get the 'csrftoken' cookie.
    """
    def get(self, request):
        # The @ensure_csrf_cookie decorator handles setting the cookie.
        # We just need to return an empty 204 No Content response,
        # or a success message if you prefer.
        return Response({"detail": "CSRF cookie set"}, status=status.HTTP_204_NO_CONTENT)
