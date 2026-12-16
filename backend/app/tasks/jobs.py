"""Celery tasks. Each task opens its own DB session and is idempotent (safe to retry)."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, select

from app.database.session import SessionLocal
from app.tasks.celery_app import celery_app

log = logging.getLogger("skillbridge.tasks")


def now():
    return datetime.now(timezone.utc)


@celery_app.task(name="app.tasks.jobs.send_email", bind=True, max_retries=6, acks_late=True)
def send_email(self, log_id: str, html: str | None = None, text: str | None = None):
    from app.core.config import settings
    from app.services.email import deliver

    with SessionLocal() as db:
        ok = deliver(db, uuid.UUID(log_id), html, text)
        if not ok:
            from app.models import EmailLog

            entry = db.get(EmailLog, uuid.UUID(log_id))
            if entry and entry.attempts < settings.EMAIL_MAX_RETRIES and not settings.TASKS_EAGER:
                raise self.retry(countdown=min(3600, 30 * 2 ** entry.attempts))
        return ok


@celery_app.task(name="app.tasks.jobs.retry_pending_emails")
def retry_pending_emails():
    """Safety net: re-queue emails stuck in queued/retrying state (e.g. broker was down)."""
    from app.core.config import settings
    from app.models import EmailLog
    from app.models.enums import EmailStatus
    from app.services.email import deliver

    with SessionLocal() as db:
        rows = db.scalars(select(EmailLog.id).where(
            EmailLog.status.in_([EmailStatus.QUEUED, EmailStatus.RETRYING]), EmailLog.contains_secret.is_(False),
            EmailLog.attempts < settings.EMAIL_MAX_RETRIES, EmailLog.updated_at < now() - timedelta(minutes=5))).all()
        for lid in rows:
            deliver(db, lid)
        return len(rows)


@celery_app.task(name="app.tasks.jobs.student_changed")
def student_changed(user_id: str, reason: str = ""):
    from app.matching.service import embed_student, match_student

    with SessionLocal() as db:
        try:
            embed_student(db, uuid.UUID(user_id))
        except Exception:
            db.rollback()
            log.exception("embedding failed for student %s", user_id)
        return match_student(db, uuid.UUID(user_id))


@celery_app.task(name="app.tasks.jobs.embed_opportunity")
def embed_opportunity(opp_id: str):
    from app.matching.service import embed_opportunity as emb

    with SessionLocal() as db:
        return emb(db, uuid.UUID(opp_id))


@celery_app.task(name="app.tasks.jobs.opportunity_published")
def opportunity_published(opp_id: str):
    """Publication pipeline: embeddings -> candidate search -> scoring -> stored results -> notifications/emails."""
    from app.matching.service import embed_opportunity as emb
    from app.matching.service import match_opportunity

    with SessionLocal() as db:
        try:
            emb(db, uuid.UUID(opp_id))
        except Exception:
            db.rollback()
            log.exception("embedding failed for opportunity %s", opp_id)
        return match_opportunity(db, uuid.UUID(opp_id), notify_students=True)


@celery_app.task(name="app.tasks.jobs.refresh_all_matches")
def refresh_all_matches():
    from app.matching.service import recompute_all

    with SessionLocal() as db:
        return recompute_all(db)


@celery_app.task(name="app.tasks.jobs.parse_resume")
def parse_resume(resume_id: str):
    from app.ai.extraction import extract_document
    from app.matching.normalizer import get_index
    from app.models import Resume, StoredFile, UserSkill
    from app.storage import get_storage

    with SessionLocal() as db:
        r = db.get(Resume, uuid.UUID(resume_id))
        if not r:
            return None
        f = db.get(StoredFile, r.file_id)
        try:
            data = get_storage().read(f.storage_key)
            ex = extract_document(data, f.content_type, get_index(db))
            have = set(db.scalars(select(UserSkill.skill_id).where(UserSkill.user_id == r.user_id)))
            d = ex.to_dict()
            for s in d["skills"]:
                s["already_in_profile"] = uuid.UUID(s["skill_id"]) in have
            r.parsed_data = d
            r.parse_status = "partial" if ex.warnings else "done"
            r.parse_message = " ".join(ex.warnings) or f"Found {len(ex.skills)} skill suggestions. Review before adding."
            new = [s for s in d["skills"] if not s["already_in_profile"]]
            from app.models import User
            from app.services.notifications import notify

            notify(db, db.get(User, r.user_id), category="match",
                   title=f"Your CV was analysed: {len(new)} new skill{'s' if len(new) != 1 else ''} found",
                   body=("Review and approve them to improve your opportunity matches: "
                         + ", ".join(s["name"] for s in new[:8]) + ("..." if len(new) > 8 else "")) if new
                   else "No new skills were found beyond the ones already in your profile.",
                   link="/student/resumes", dedupe_key=f"cv_parsed:{r.id}:{r.file_id}")
        except Exception as exc:
            log.exception("CV parsing failed")
            r.parse_status, r.parse_message = "failed", f"Could not read this file ({type(exc).__name__})."
        r.parsed_at = now()
        db.commit()
        return r.parse_status


@celery_app.task(name="app.tasks.jobs.expire_opportunities")
def expire_opportunities():
    from app.models import Opportunity
    from app.models.enums import OpportunityStatus

    with SessionLocal() as db:
        rows = db.scalars(select(Opportunity).where(
            Opportunity.status.in_([OpportunityStatus.PUBLISHED, OpportunityStatus.PAUSED]),
            Opportunity.application_deadline.is_not(None), Opportunity.application_deadline <= now())).all()
        for o in rows:
            o.status, o.closed_at = OpportunityStatus.EXPIRED, now()
        db.commit()
        return len(rows)


@celery_app.task(name="app.tasks.jobs.deadline_reminders")
def deadline_reminders(days: int | None = None):
    from app.models import Opportunity, SavedOpportunity, User
    from app.models.enums import OpportunityStatus
    from app.services.notifications import notify
    from app.services.opportunities import setting

    with SessionLocal() as db:
        days = days or int(setting(db, "deadline_reminder_days", 3))
        rows = db.execute(select(SavedOpportunity, Opportunity).join(Opportunity, Opportunity.id == SavedOpportunity.opportunity_id)
                          .where(Opportunity.status == OpportunityStatus.PUBLISHED,
                                 Opportunity.application_deadline.between(now(), now() + timedelta(days=days)))).all()
        sent = 0
        for s, o in rows:
            u = db.get(User, s.user_id)
            n = notify(db, u, category="opportunity", title=f"Deadline approaching: {o.title}",
                       body=f"Applications close on {o.application_deadline:%d %b %Y}.", link=f"/opportunities/{o.id}",
                       email_template="deadline_approaching",
                       email_context={"title": o.title, "org": o.organization.name, "deadline": f"{o.application_deadline:%d %b %Y %H:%M} UTC",
                                      "opp_id": str(o.id)},
                       dedupe_key=f"deadline:{o.id}:{u.id}", pref_field="deadline_reminders")
            sent += int(n is not None)
        db.commit()
        return sent


@celery_app.task(name="app.tasks.jobs.send_digests")
def send_digests(period: str = "daily"):
    from app.models import MatchingResult, MatchNotificationHistory, NotificationPreference, Opportunity, User
    from app.models.enums import OpportunityStatus
    from app.services.email import queue_email

    since = now() - (timedelta(days=1) if period == "daily" else timedelta(days=7))
    with SessionLocal() as db:
        prefs = db.scalars(select(NotificationPreference).where(NotificationPreference.frequency == period,
                                                                NotificationPreference.email_enabled.is_(True),
                                                                NotificationPreference.match_alerts_enabled.is_(True))).all()
        count = 0
        for p in prefs:
            rows = db.execute(
                select(MatchNotificationHistory, Opportunity, MatchingResult)
                .join(Opportunity, Opportunity.id == MatchNotificationHistory.opportunity_id)
                .join(MatchingResult, and_(MatchingResult.opportunity_id == Opportunity.id, MatchingResult.student_id == p.user_id))
                .where(MatchNotificationHistory.student_id == p.user_id, MatchNotificationHistory.channel == "in_app",
                       MatchNotificationHistory.created_at >= since, Opportunity.status == OpportunityStatus.PUBLISHED)).all()
            fresh = []
            for h, o, m in rows:
                exists = db.scalar(select(MatchNotificationHistory.id).where(
                    MatchNotificationHistory.student_id == p.user_id, MatchNotificationHistory.opportunity_id == o.id,
                    MatchNotificationHistory.match_version == h.match_version, MatchNotificationHistory.channel == "digest"))
                if not exists:
                    fresh.append((h, o, m))
            if not fresh:
                continue
            u = db.get(User, p.user_id)
            log_ = queue_email(db, to=u.email, template="digest", user_id=u.id,
                               context={"period": period, "matches": [{"title": o.title, "org": o.organization.name,
                                                                        "score": f"{m.total_score:.0f}"} for _, o, m in fresh]},
                               dedupe_key=f"digest:{period}:{u.id}:{now():%Y%m%d}")
            for h, o, m in fresh:
                db.add(MatchNotificationHistory(student_id=u.id, opportunity_id=o.id, match_version=h.match_version,
                                                channel="digest", score=m.total_score, email_log_id=log_.id if log_ else None))
            p.last_digest_sent_at = now()
            db.commit()
            count += 1
        return count


@celery_app.task(name="app.tasks.jobs.init_embedding_model")
def init_embedding_model():
    from app.matching import semantic

    p = semantic.load(force=True)
    return semantic.status() | {"ready": p is not None}
