import uuid

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.database.session import SessionLocal, engine
from app.models import Base, Skill, User, UserSkill
from app.models.enums import AccountStatus, Proficiency
from tests.conftest import _alembic_cfg


def _user(db, email=None):
    u = User(email=email or f"db-{uuid.uuid4().hex[:8]}@example.com", full_name="DB Test", password_hash="x",
             status=AccountStatus.ACTIVE)
    db.add(u)
    db.flush()
    return u


def test_foreign_key_enforced():
    with SessionLocal() as db:
        db.add(UserSkill(user_id=uuid.uuid4(), skill_id=uuid.uuid4(), proficiency=Proficiency.BEGINNER, source="manual"))
        with pytest.raises(IntegrityError):
            db.flush()


def test_unique_email_case_insensitive_and_unique_user_skill():
    with SessionLocal() as db:
        _user(db, "same@example.com")
        db.commit()
        with pytest.raises(IntegrityError):
            _user(db, "same@example.com")  # exact duplicate
        db.rollback()
        with pytest.raises(IntegrityError):
            _user(db, "Same@Example.com")  # mixed case is rejected by the CHECK constraint
        db.rollback()
        u = _user(db)
        sk = db.scalar(select(Skill).where(Skill.name == "Python"))
        db.add(UserSkill(user_id=u.id, skill_id=sk.id, proficiency=Proficiency.BEGINNER, source="manual"))
        db.flush()
        db.add(UserSkill(user_id=u.id, skill_id=sk.id, proficiency=Proficiency.EXPERT, source="manual"))
        with pytest.raises(IntegrityError):
            db.flush()


def test_transaction_rollback_leaves_no_partial_data():
    email = f"rollback-{uuid.uuid4().hex[:6]}@example.com"
    with SessionLocal() as db:
        u = _user(db, email)
        db.add(UserSkill(user_id=u.id, skill_id=uuid.uuid4(), proficiency=Proficiency.BEGINNER, source="manual"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(User).where(User.email == email)) == 0


def test_check_constraints_on_enums():
    with SessionLocal() as db:
        u = _user(db)
        db.commit()
        from sqlalchemy import text

        with pytest.raises(Exception):
            db.execute(text("UPDATE users SET status = 'super_admin' WHERE id = :i"), {"i": u.id})
            db.flush()
        db.rollback()


def test_models_match_migrations():
    """Alembic head must describe exactly the ORM models (no un-migrated changes)."""
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        diff = compare_metadata(ctx, Base.metadata)
    assert diff == [], diff


def test_migration_head_is_single():
    from alembic.script import ScriptDirectory

    heads = ScriptDirectory.from_config(_alembic_cfg()).get_heads()
    assert len(heads) == 1


def test_pgvector_extension_installed():
    from sqlalchemy import text

    with engine.connect() as c:
        assert c.execute(text("SELECT extname FROM pg_extension WHERE extname = 'vector'")).scalar() == "vector"
