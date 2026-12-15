"""Local sentence-embedding provider with graceful degradation.

If the model (or the sentence-transformers package) is unavailable, `available()` is False and the matching
engine falls back to exact / alias / related-skill matching. Errors are recorded in `ai_model_status`.
"""
from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from typing import Protocol

import numpy as np

from app.core.config import settings

log = logging.getLogger("skillbridge.ai")


class EmbeddingProvider(Protocol):
    model_name: str
    dim: int

    def encode(self, texts: list[str]) -> np.ndarray: ...


class SentenceTransformerProvider:
    def __init__(self, model_name: str, cache_dir: str):
        from sentence_transformers import SentenceTransformer  # heavy import, deferred

        self.model_name = model_name
        self.model = SentenceTransformer(model_name, cache_folder=cache_dir, device="cpu")
        self.dim = int(self.model.get_sentence_embedding_dimension())

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False))


_state: dict = {"provider": None, "status": "not_loaded", "error": None, "attempted": False}
_lock = threading.Lock()


def _record_status(status: str, error: str | None) -> None:
    try:
        from sqlalchemy import select

        from app.database.session import SessionLocal
        from app.models import ModelStatus

        with SessionLocal() as db:
            row = db.scalar(select(ModelStatus).where(ModelStatus.model_name == settings.EMBEDDING_MODEL))
            if not row:
                row = ModelStatus(model_name=settings.EMBEDDING_MODEL, status=status, load_attempts=0)
                db.add(row)
            row.status, row.last_error = status, error
            row.last_checked_at = datetime.now(timezone.utc)
            row.load_attempts = (row.load_attempts or 0) + (1 if status in ("ready", "unavailable") else 0)
            db.commit()
    except Exception:  # status recording must never break matching
        log.debug("could not record model status", exc_info=True)


def load(force: bool = False) -> EmbeddingProvider | None:
    with _lock:
        if _state["provider"] is not None and not force:
            return _state["provider"]
        if _state["attempted"] and not force:
            return None
        _state["attempted"] = True
        if not settings.EMBEDDINGS_ENABLED:
            _state.update(status="disabled", error="EMBEDDINGS_ENABLED=false")
            _record_status("disabled", _state["error"])
            return None
        _state["status"] = "loading"
        try:
            p = SentenceTransformerProvider(settings.EMBEDDING_MODEL, settings.MODEL_CACHE_DIR)
            if p.dim != settings.EMBEDDING_DIM:
                raise RuntimeError(f"Model dimension {p.dim} does not match EMBEDDING_DIM={settings.EMBEDDING_DIM}")
            _state.update(provider=p, status="ready", error=None)
            _record_status("ready", None)
            log.info("Embedding model ready: %s", settings.EMBEDDING_MODEL)
            return p
        except Exception as exc:
            _state.update(provider=None, status="unavailable", error=f"{type(exc).__name__}: {exc}"[:1000])
            _record_status("unavailable", _state["error"])
            log.warning("Embedding model unavailable, falling back to exact/alias matching: %s", exc)
            return None


def get_provider() -> EmbeddingProvider | None:
    if _state["provider"] is not None:
        return _state["provider"]
    if _state["attempted"]:
        return None
    return load()


def set_provider(provider: EmbeddingProvider | None, status: str | None = None) -> None:
    """Inject a provider (tests) or disable semantic matching."""
    with _lock:
        _state.update(provider=provider, attempted=True, status=status or ("ready" if provider else "unavailable"),
                      error=None if provider else "disabled for this process")


def status() -> dict:
    return {
        "model": settings.EMBEDDING_MODEL,
        "status": _state["status"],
        "error": _state["error"],
        "enabled": settings.EMBEDDINGS_ENABLED,
        "fallback": "exact, alias and related-skill matching" if _state["provider"] is None else None,
    }


def cosine_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a = a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-12)
    b = b / (np.linalg.norm(b, axis=1, keepdims=True) + 1e-12)
    return a @ b.T
