from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

celery_app = Celery("skillbridge", broker=settings.REDIS_URL, backend=settings.REDIS_URL, include=["app.tasks.jobs"])
celery_app.conf.update(
    task_always_eager=settings.TASKS_EAGER,
    task_eager_propagates=False,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_serializer="json",
    accept_content=["json"],
    result_expires=3600,
    timezone="UTC",
    broker_connection_retry_on_startup=True,
    beat_schedule={
        "expire-opportunities": {"task": "app.tasks.jobs.expire_opportunities", "schedule": 600.0},
        "retry-failed-emails": {"task": "app.tasks.jobs.retry_pending_emails", "schedule": 300.0},
        "deadline-reminders": {"task": "app.tasks.jobs.deadline_reminders", "schedule": crontab(hour=8, minute=0)},
        "daily-digest": {"task": "app.tasks.jobs.send_digests", "schedule": crontab(hour=7, minute=30), "args": ("daily",)},
        "weekly-digest": {
            "task": "app.tasks.jobs.send_digests",
            "schedule": crontab(hour=7, minute=45, day_of_week=1),
            "args": ("weekly",),
        },
        "refresh-recommendations": {"task": "app.tasks.jobs.refresh_all_matches", "schedule": crontab(hour=2, minute=0)},
    },
)
