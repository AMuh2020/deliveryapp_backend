from celery import Celery

app = Celery('delivery_app',
            )

app.config_from_object('delivery_app.settings', namespace='CELERY')

app.autodiscover_tasks()