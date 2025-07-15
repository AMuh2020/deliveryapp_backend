import firebase_admin
from firebase_admin import credentials
from django.conf import settings

cred = credentials.Certificate(settings.BASE_DIR / 'keys' / 'amal-delivery-firebase-adminsdk-7obn8-1ba3727ec3.json')
default_app = firebase_admin.initialize_app(cred)
print(default_app.name)