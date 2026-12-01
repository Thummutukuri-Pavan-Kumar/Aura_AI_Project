
from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "aura_ai",
    broker=settings.redis_url,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    broker_connection_max_retries=10,
    task_default_queue="aura",
    task_default_delivery_mode="persistent",
    timezone="UTC",
    enable_utc=True,
)
