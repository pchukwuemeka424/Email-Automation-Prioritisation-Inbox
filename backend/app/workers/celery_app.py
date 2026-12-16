"""Celery application configuration."""

from celery import Celery
from celery.schedules import crontab

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "inbox_sentinel",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=[
        "app.workers.tasks",
        "app.workers.scheduled",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_default_queue="default",
    task_routes={
        "app.workers.tasks.sync_email_account": {"queue": "email"},
        "app.workers.tasks.process_email_task": {"queue": "email"},
        "app.workers.tasks.send_telegram_notification": {"queue": "notifications"},
        "app.workers.tasks.send_whatsapp_notification": {"queue": "notifications"},
        "app.workers.scheduled.*": {"queue": "scheduled"},
    },
    beat_schedule={
        "sync-all-accounts": {
            "task": "app.workers.scheduled.sync_all_accounts",
            "schedule": float(settings.email_sync_interval_seconds),
        },
        "dispatch-scheduled-notifications": {
            "task": "app.workers.scheduled.dispatch_notifications",
            "schedule": 60.0,
        },
        "deadline-reminders": {
            "task": "app.workers.scheduled.schedule_deadline_reminders",
            "schedule": crontab(minute="*/15"),
        },
        "daily-briefings": {
            "task": "app.workers.scheduled.send_daily_briefings",
            "schedule": crontab(minute="*/10"),
        },
        "renew-watches": {
            "task": "app.workers.scheduled.renew_provider_watches",
            "schedule": crontab(hour="*/6", minute=0),
        },
        "reprocess-stuck-emails": {
            "task": "app.workers.scheduled.reprocess_stuck_emails",
            "schedule": 180.0,
        },
        "backfill-intelligence": {
            "task": "app.workers.scheduled.backfill_intelligence_task",
            "schedule": 90.0,
        },
        "poll-telegram-updates": {
            "task": "app.workers.scheduled.poll_telegram_updates",
            "schedule": 5.0,
        },
        "enforce-retention": {
            "task": "app.workers.scheduled.enforce_data_retention",
            "schedule": crontab(hour=3, minute=15),
        },
    },
)
