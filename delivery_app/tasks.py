from django.tasks import task
import logging

logger = logging.getLogger(__name__)

@task()
def debug_task():
    """
    A simple debug task to verify the background tasks infrastructure.
    """
    logger.info("DEBUG: debug_task started")
    print("DEBUG: debug_task executed in the background!")
    return "Task completed successfully"
