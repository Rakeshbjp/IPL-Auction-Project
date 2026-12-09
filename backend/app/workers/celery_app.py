"""
Celery Worker Application backed by Redis Broker & Result Backend.
"""

from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "ipl_auction_workers",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
    include=["app.workers.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    result_expires=3600,
)
