"""Queue background jobs *after* the DB transaction commits, so workers always see committed data.

Usage: defer(db, "app.tasks.jobs.send_email", log_id)
"""
from __future__ import annotations

import logging
import threading
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm import Session

from app.core.config import settings

log = logging.getLogger("skillbridge.dispatch")
_KEY = "_deferred_tasks"


def defer(db: Session, task_name: str, *args: Any, **kwargs: Any) -> None:
    db.info.setdefault(_KEY, []).append((task_name, args, kwargs))


def enqueue(task_name: str, *args: Any, **kwargs: Any) -> None:
    from app.tasks.celery_app import celery_app

    task = celery_app.tasks.get(task_name)
    if task is None:
        import app.tasks.jobs  # noqa: F401  (registers tasks)

        task = celery_app.tasks[task_name]
    if settings.TASKS_EAGER:
        task.apply(args=args, kwargs=kwargs)
        return
    try:
        task.apply_async(args=args, kwargs=kwargs, retry=False)
    except Exception as exc:  # broker unavailable: degrade gracefully by running in a thread
        log.warning("Broker unavailable (%s); running %s inline", exc, task_name)
        threading.Thread(target=lambda: task.apply(args=args, kwargs=kwargs), daemon=True).start()


@event.listens_for(Session, "after_commit")
def _after_commit(session: Session) -> None:
    if session.in_nested_transaction():
        return  # a SAVEPOINT was released; wait for the real commit so workers can see the rows
    pending = session.info.pop(_KEY, [])
    for name, args, kwargs in pending:
        try:
            enqueue(name, *args, **kwargs)
        except Exception:  # never break the request because a job could not be queued
            log.exception("Failed to enqueue %s", name)


@event.listens_for(Session, "after_rollback")
def _after_rollback(session: Session) -> None:
    if session.in_nested_transaction():
        return  # only a SAVEPOINT rolled back; jobs queued by the outer transaction still apply
    session.info.pop(_KEY, None)
