from django.shortcuts import render

# Create your views here.

# homepage view
def index(request):
    return render(request, 'index.html')

# gonna use tabler for the dashboard