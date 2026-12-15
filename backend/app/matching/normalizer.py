"""Central skill normalization: map free-text skill names to canonical taxonomy skills.

Resolution order (first hit wins), each result tagged with the method used:
  exact   - normalized text equals a canonical skill name
  alias   - normalized text equals a registered alias (JS -> JavaScript)
  variant - after removing versions/qualifiers ("HTML5", "Python Programming", "Basic Networking")
  compact - after removing spaces/punctuation ("Postgre SQL" -> PostgreSQL)
  fuzzy   - RapidFuzz ratio >= 92 for strings of length >= 5 (typos)
"""
from __future__ import annotations

import re
import threading
import time
import unicodedata
import uuid
from dataclasses import dataclass

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session

_WS = re.compile(r"\s+")
_QUALIFIER_SUFFIXES = (
    " programming language", " programming", " language", " framework", " library", " basics",
    " fundamentals", " development", " skills", " skill",
)
_QUALIFIER_PREFIXES = ("basic ", "basics of ", "advanced ", "intro to ", "introduction to ", "fundamentals of ", "knowledge of ", "experience with ")
_VERSION = re.compile(r"(?:\s*v?\d+(?:\.\d+)*)$")


def normalize_text(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).strip().lower()
    t = t.replace("’", "'").replace("–", "-")
    t = re.sub(r"[\"'`]", "", t)
    t = _WS.sub(" ", t)
    return t.strip(" .,;:-")


def compact(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]", "", text)


@dataclass(frozen=True)
class Resolution:
    skill_id: uuid.UUID
    name: str
    method: str
    confidence: float


class SkillIndex:
    def __init__(self, skills: list[tuple[uuid.UUID, str]], aliases: list[tuple[uuid.UUID, str]]):
        self.names: dict[uuid.UUID, str] = {sid: name for sid, name in skills}
        self.by_name: dict[str, uuid.UUID] = {normalize_text(n): sid for sid, n in skills}
        self.by_alias: dict[str, uuid.UUID] = {}
        for sid, a in aliases:
            self.by_alias.setdefault(normalize_text(a), sid)
        self.by_compact: dict[str, uuid.UUID] = {}
        for k, sid in list(self.by_name.items()) + list(self.by_alias.items()):
            c = compact(k)
            if len(c) >= 2:
                self.by_compact.setdefault(c, sid)
        self._fuzzy_keys = [k for k in list(self.by_name) + list(self.by_alias) if len(k) >= 5]

    def _direct(self, t: str) -> tuple[uuid.UUID, str] | None:
        if t in self.by_name:
            return self.by_name[t], "exact"
        if t in self.by_alias:
            return self.by_alias[t], "alias"
        return None

    def resolve(self, text: str, allow_fuzzy: bool = True) -> Resolution | None:
        t = normalize_text(text)
        if not t:
            return None
        hit = self._direct(t)
        if hit:
            return Resolution(hit[0], self.names[hit[0]], hit[1], 1.0)
        variants = {_VERSION.sub("", t).strip()}
        for suf in _QUALIFIER_SUFFIXES:
            if t.endswith(suf):
                variants.add(t[: -len(suf)].strip())
        for pre in _QUALIFIER_PREFIXES:
            if t.startswith(pre):
                variants.add(t[len(pre):].strip())
        for v in list(variants):
            variants.add(_VERSION.sub("", v).strip())
        for v in variants:
            if v and v != t:
                hit = self._direct(v)
                if hit:
                    return Resolution(hit[0], self.names[hit[0]], "variant", 0.95)
        c = compact(t)
        if c in self.by_compact:
            sid = self.by_compact[c]
            return Resolution(sid, self.names[sid], "compact", 0.95)
        if allow_fuzzy and len(t) >= 5 and self._fuzzy_keys:
            best = process.extractOne(t, self._fuzzy_keys, scorer=fuzz.ratio, score_cutoff=92)
            if best:
                key = best[0]
                sid = self.by_name.get(key) or self.by_alias[key]
                return Resolution(sid, self.names[sid], "fuzzy", round(best[1] / 100, 3))
        return None

    def surface_forms(self) -> dict[str, uuid.UUID]:
        """All normalized names+aliases (for text extraction)."""
        d = dict(self.by_alias)
        d.update(self.by_name)
        return d


_cache: dict[str, object] = {"index": None, "at": 0.0}
_lock = threading.Lock()
TTL_SECONDS = 30


def get_index(db: Session, force: bool = False) -> SkillIndex:
    from app.models import Skill, SkillAlias

    with _lock:
        if not force and _cache["index"] is not None and time.time() - float(_cache["at"]) < TTL_SECONDS:
            return _cache["index"]  # type: ignore[return-value]
        skills = db.execute(select(Skill.id, Skill.name).where(Skill.is_active.is_(True), Skill.merged_into_id.is_(None))).all()
        aliases = db.execute(select(SkillAlias.skill_id, SkillAlias.alias)).all()
        idx = SkillIndex([(a, b) for a, b in skills], [(a, b) for a, b in aliases])
        _cache["index"], _cache["at"] = idx, time.time()
        return idx


def invalidate_index() -> None:
    with _lock:
        _cache["index"] = None
