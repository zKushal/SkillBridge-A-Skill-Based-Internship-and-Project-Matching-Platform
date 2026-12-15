"""SkillBridge hybrid matching engine (pure, deterministic, side-effect free).

All inputs are plain dataclasses so a stored `input_snapshot` can be replayed to reproduce a score exactly.
Semantic similarities are *inputs* (pre-computed by the service layer), never computed here.

Scoring (default weights, configurable by administrators):
  required skills 60 | preferred skills 15 | proficiency 10 | education & experience 10 | location & preferences 5
Components that do not apply to an opportunity (e.g. no preferred skills) are marked N/A and their weight is
redistributed proportionally, so candidates are not penalised for optional requirements that do not exist.
Hard eligibility (mandatory requirements) is evaluated separately and never folded into the score.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from rapidfuzz import fuzz

ALGORITHM_VERSION = "hybrid-1.0"
PROFICIENCY_LABEL = {1: "Beginner", 2: "Intermediate", 3: "Advanced", 4: "Expert"}
SELF_REPORTED_FACTOR = 0.9  # proficiency without supporting evidence is not treated as fully verified


@dataclass
class StudentSkillIn:
    skill_id: str
    name: str
    proficiency: int  # 1..4
    entered_name: str | None = None
    evidenced: bool = False  # backed by a project, certification or experience entry
    years: float | None = None


@dataclass
class StudentIn:
    user_id: str
    skills: list[StudentSkillIn]
    education_rank: int | None = None  # None = not provided
    education_fields: list[str] = field(default_factory=list)
    years_experience: float = 0.0
    has_experience_data: bool = False
    certifications: list[str] = field(default_factory=list)
    preferred_types: list[str] = field(default_factory=list)
    preferred_arrangements: list[str] = field(default_factory=list)
    preferred_locations: list[str] = field(default_factory=list)
    willing_to_relocate: bool = False
    country: str | None = None
    city: str | None = None
    work_authorization_countries: list[str] = field(default_factory=list)


@dataclass
class RequirementIn:
    skill_id: str
    name: str
    kind: str  # required | preferred
    importance: int = 3  # 1..5
    min_proficiency: int | None = None  # 1..4
    mandatory: bool = False


@dataclass
class OpportunityIn:
    opportunity_id: str
    opportunity_type: str
    requirements: list[RequirementIn]
    min_education_rank: int | None = None
    preferred_education_rank: int | None = None
    education_mandatory: bool = False
    required_degree_field: str | None = None
    min_experience_years: float = 0.0
    mandatory_certifications: list[str] = field(default_factory=list)
    work_authorization_country: str | None = None
    onsite_required: bool = False
    work_arrangement: str = "onsite"
    country: str | None = None
    city: str | None = None


@dataclass
class Config:
    required_weight: float = 60
    preferred_weight: float = 15
    proficiency_weight: float = 10
    education_weight: float = 10
    preference_weight: float = 5
    related_credit: float = 0.5
    semantic_credit: float = 0.4
    semantic_threshold: float = 0.72


@dataclass
class SkillDetail:
    requirement_skill_id: str
    requirement_skill_name: str
    requirement_kind: str
    importance: int
    match_type: str  # exact | alias | related | semantic | missing
    matched_student_skill: str | None
    credit: float
    similarity: float | None
    proficiency_met: bool | None
    student_proficiency: str | None
    required_proficiency: str | None
    evidence: str  # evidenced | self_reported | none
    mandatory: bool
    note: str


@dataclass
class EligibilityIssue:
    requirement: str
    status: str  # unmet | unknown
    message: str


@dataclass
class MatchOutput:
    total_score: float
    required_score: float | None
    preferred_score: float | None
    proficiency_score: float | None
    education_score: float | None
    preference_score: float | None
    applied_weights: dict[str, float]
    details: list[SkillDetail]
    matched_skills: list[dict]
    partial_matches: list[dict]
    missing_skills: list[dict]
    additional_skills: list[str]
    is_eligible: bool
    eligibility_issues: list[EligibilityIssue]
    explanation: list[str]
    algorithm_version: str
    semantic_used: bool
    input_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _norm(s: str | None) -> str:
    return (s or "").strip().lower()


def _pct(x: float | None) -> float | None:
    return None if x is None else round(x * 100, 1)


def snapshot(student: StudentIn, opp: OpportunityIn, config: Config, relations: dict[str, dict[str, float]],
             semantic: dict[str, dict[str, float]]) -> dict:
    return {
        "student": asdict(student),
        "opportunity": asdict(opp),
        "config": asdict(config),
        "relations": {k: dict(sorted(v.items())) for k, v in sorted(relations.items())},
        "semantic": {k: dict(sorted(v.items())) for k, v in sorted(semantic.items())},
        "algorithm_version": ALGORITHM_VERSION,
    }


def hash_snapshot(snap: dict) -> str:
    return hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest()


def compute_match(
    student: StudentIn,
    opp: OpportunityIn,
    config: Config | None = None,
    relations: dict[str, dict[str, float]] | None = None,
    semantic: dict[str, dict[str, float]] | None = None,
) -> MatchOutput:
    """relations[req_skill_id][student_skill_id] = strength (0..1): taxonomy evidence of a related skill.
    semantic[req_skill_id][student_skill_id] = cosine similarity from the embedding model (optional)."""
    config = config or Config()
    relations = relations or {}
    semantic = semantic or {}
    by_id = {s.skill_id: s for s in student.skills}
    used_student_skills: set[str] = set()
    details: list[SkillDetail] = []
    semantic_used = False

    for req in opp.requirements:
        req_prof = PROFICIENCY_LABEL.get(req.min_proficiency or 0)
        s = by_id.get(req.skill_id)
        if s is not None:
            alias = bool(s.entered_name) and _norm(s.entered_name) != _norm(s.name)
            met = None if req.min_proficiency is None else s.proficiency >= req.min_proficiency
            used_student_skills.add(s.skill_id)
            note = (
                f"Listed in profile as '{s.entered_name}', recognised as {s.name}" if alias else "Skill listed in profile"
            )
            if met is False:
                note += f"; proficiency {PROFICIENCY_LABEL[s.proficiency]} is below the requested {req_prof}"
            details.append(SkillDetail(
                req.skill_id, req.name, req.kind, req.importance, "alias" if alias else "exact", s.name, 1.0, None, met,
                PROFICIENCY_LABEL.get(s.proficiency), req_prof, "evidenced" if s.evidenced else "self_reported",
                req.mandatory, note,
            ))
            continue
        # related (taxonomy) evidence
        best: tuple[float, str, str, float | None] | None = None  # credit, type, student skill id, similarity
        for sid, strength in relations.get(req.skill_id, {}).items():
            if sid in by_id:
                credit = round(config.related_credit * max(0.0, min(1.0, strength)), 4)
                if best is None or credit > best[0]:
                    best = (credit, "related", sid, None)
        for sid, sim in semantic.get(req.skill_id, {}).items():
            if sid in by_id and sim >= config.semantic_threshold:
                credit = round(config.semantic_credit * sim, 4)
                if best is None or credit > best[0]:
                    best = (credit, "semantic", sid, round(sim, 4))
        if best:
            credit, mtype, sid, sim = best
            semantic_used = semantic_used or mtype == "semantic"
            ss = by_id[sid]
            used_student_skills.add(sid)
            note = (
                f"Possible related skill: your {ss.name} may partially cover {req.name}. Verify with evidence; "
                f"not counted as an exact match."
                if mtype == "related"
                else f"Semantically similar to your {ss.name} (similarity {sim:.2f}). Unverified; partial credit only."
            )
            details.append(SkillDetail(
                req.skill_id, req.name, req.kind, req.importance, mtype, ss.name, credit, sim, None,
                PROFICIENCY_LABEL.get(ss.proficiency), req_prof, "evidenced" if ss.evidenced else "self_reported",
                req.mandatory, note,
            ))
        else:
            details.append(SkillDetail(
                req.skill_id, req.name, req.kind, req.importance, "missing", None, 0.0, None, None, None, req_prof,
                "none", req.mandatory, "Not found in your profile",
            ))

    def weighted(kind: str) -> float | None:
        items = [d for d in details if d.requirement_kind == kind]
        if not items:
            return None
        total_w = sum(d.importance for d in items)
        return sum(d.importance * d.credit for d in items) / total_w

    required_score = weighted("required")
    preferred_score = weighted("preferred")

    # proficiency: over directly matched skills; 0 if requirements exist but none matched directly
    direct = [d for d in details if d.match_type in ("exact", "alias")]
    proficiency_score: float | None
    if not details:
        proficiency_score = None
    elif not direct:
        proficiency_score = 0.0
    else:
        num = den = 0.0
        for d in direct:
            s = by_id[d.requirement_skill_id]
            req = next(r for r in opp.requirements if r.skill_id == d.requirement_skill_id)
            fit = 1.0 if not req.min_proficiency else min(1.0, s.proficiency / req.min_proficiency)
            if not s.evidenced:
                fit *= SELF_REPORTED_FACTOR
            num += d.importance * fit
            den += d.importance
        proficiency_score = num / den

    # education & experience
    edu_parts: list[float] = []
    if opp.min_education_rank:
        if student.education_rank is None:
            edu_parts.append(0.0)
        else:
            edu_parts.append(1.0 if student.education_rank >= opp.min_education_rank else 0.5 * student.education_rank / opp.min_education_rank)
    if opp.preferred_education_rank:
        rank = student.education_rank or 0
        edu_parts.append(1.0 if rank >= opp.preferred_education_rank else rank / opp.preferred_education_rank)
    if opp.min_experience_years > 0:
        edu_parts.append(min(1.0, student.years_experience / opp.min_experience_years))
    education_score = sum(edu_parts) / len(edu_parts) if edu_parts else None

    # location & work preferences
    pref_parts: list[float] = []
    if student.preferred_arrangements:
        if opp.work_arrangement in student.preferred_arrangements:
            pref_parts.append(1.0)
        elif opp.work_arrangement == "hybrid" or "hybrid" in student.preferred_arrangements:
            pref_parts.append(0.5)
        else:
            pref_parts.append(0.0)
    if opp.work_arrangement != "remote" and (opp.city or opp.country):
        locs = {_norm(x) for x in student.preferred_locations}
        if opp.city and (_norm(opp.city) == _norm(student.city) or _norm(opp.city) in locs):
            pref_parts.append(1.0)
        elif opp.country and _norm(opp.country) == _norm(student.country):
            pref_parts.append(0.7 if opp.city else 1.0)
        elif student.willing_to_relocate:
            pref_parts.append(0.5)
        elif student.city or student.country:
            pref_parts.append(0.0)
    if student.preferred_types:
        pref_parts.append(1.0 if opp.opportunity_type in student.preferred_types else 0.0)
    preference_score = sum(pref_parts) / len(pref_parts) if pref_parts else None

    components = {
        "required_skills": (required_score, config.required_weight),
        "preferred_skills": (preferred_score, config.preferred_weight),
        "proficiency": (proficiency_score, config.proficiency_weight),
        "education_experience": (education_score, config.education_weight),
        "location_preferences": (preference_score, config.preference_weight),
    }
    applicable = {k: (s, w) for k, (s, w) in components.items() if s is not None and w > 0}
    wsum = sum(w for _, w in applicable.values())
    total = sum(s * w for s, w in applicable.values()) / wsum if wsum else 0.0
    applied_weights = {k: round(100 * w / wsum, 2) if k in applicable else 0.0 for k, (_, w) in components.items()}

    # hard eligibility
    issues: list[EligibilityIssue] = []
    for d in details:
        if d.mandatory and d.match_type not in ("exact", "alias"):
            issues.append(EligibilityIssue(f"skill:{d.requirement_skill_name}", "unmet",
                                           f"Mandatory skill {d.requirement_skill_name} is not in your profile"))
        elif d.mandatory and d.proficiency_met is False:
            issues.append(EligibilityIssue(f"skill:{d.requirement_skill_name}", "unmet",
                                           f"Mandatory skill {d.requirement_skill_name} requires {d.required_proficiency} proficiency"))
    if opp.education_mandatory and opp.min_education_rank:
        if student.education_rank is None:
            issues.append(EligibilityIssue("education", "unknown", "Required education level: add your education to confirm"))
        elif student.education_rank < opp.min_education_rank:
            issues.append(EligibilityIssue("education", "unmet", "Your education level is below the required minimum"))
    if opp.education_mandatory and opp.required_degree_field:
        if not student.education_fields:
            issues.append(EligibilityIssue("degree_field", "unknown", f"Required field of study: {opp.required_degree_field}"))
        elif max(fuzz.partial_ratio(_norm(opp.required_degree_field), _norm(f)) for f in student.education_fields) < 80:
            issues.append(EligibilityIssue("degree_field", "unmet", f"Required field of study: {opp.required_degree_field}"))
    for cert in opp.mandatory_certifications:
        if not any(fuzz.token_set_ratio(_norm(cert), _norm(c)) >= 85 for c in student.certifications):
            issues.append(EligibilityIssue(f"certification:{cert}", "unmet", f"Mandatory certification not found: {cert}"))
    if opp.work_authorization_country:
        auth = {_norm(c) for c in student.work_authorization_countries} | ({_norm(student.country)} if student.country else set())
        if _norm(opp.work_authorization_country) not in auth:
            issues.append(EligibilityIssue("work_authorization", "unknown" if not student.country else "unmet",
                                           f"Work authorization required for {opp.work_authorization_country} (self-declared)"))
    if opp.onsite_required and opp.work_arrangement != "remote":
        same_city = opp.city and _norm(opp.city) in ({_norm(student.city)} | {_norm(x) for x in student.preferred_locations})
        same_country = not opp.city and opp.country and _norm(opp.country) == _norm(student.country)
        if not (same_city or same_country or student.willing_to_relocate):
            where = opp.city or opp.country or "the listed location"
            issues.append(EligibilityIssue("onsite_availability", "unmet" if (student.city or student.country) else "unknown",
                                           f"On-site availability required in {where}"))
    is_eligible = not any(i.status == "unmet" for i in issues)

    matched = [
        {"skill": d.requirement_skill_name, "kind": d.requirement_kind, "type": d.match_type,
         "student_skill": d.matched_student_skill, "proficiency_met": d.proficiency_met, "evidence": d.evidence}
        for d in details if d.match_type in ("exact", "alias")
    ]
    partial = [
        {"skill": d.requirement_skill_name, "kind": d.requirement_kind, "type": d.match_type,
         "student_skill": d.matched_student_skill, "similarity": d.similarity, "credit": d.credit, "note": d.note}
        for d in details if d.match_type in ("related", "semantic")
    ]
    missing = [
        {"skill": d.requirement_skill_name, "kind": d.requirement_kind, "importance": d.importance, "mandatory": d.mandatory}
        for d in details if d.match_type == "missing"
    ]
    additional = sorted(s.name for s in student.skills if s.skill_id not in used_student_skills)

    expl: list[str] = []
    req_total = sum(1 for r in opp.requirements if r.kind == "required")
    req_direct = sum(1 for d in details if d.requirement_kind == "required" and d.match_type in ("exact", "alias"))
    if req_total:
        expl.append(f"You directly match {req_direct} of {req_total} required skills (weighted by importance: {_pct(required_score)}%).")
    if preferred_score is not None:
        expl.append(f"Preferred skills coverage: {_pct(preferred_score)}%.")
    else:
        expl.append("This opportunity lists no preferred skills; that weight was redistributed.")
    if partial:
        expl.append("Partial credit was given for related or semantically similar skills; these are not verified exact matches.")
    if proficiency_score is not None:
        expl.append(f"Proficiency fit: {_pct(proficiency_score)}% (self-reported skills without project/certification evidence count at {int(SELF_REPORTED_FACTOR*100)}%).")
    if education_score is None:
        expl.append("No education or experience requirement applies.")
    else:
        expl.append(f"Education and experience fit: {_pct(education_score)}%.")
    if preference_score is None:
        expl.append("No location or work-preference comparison applied.")
    else:
        expl.append(f"Location and work preference fit: {_pct(preference_score)}%.")
    if missing:
        expl.append("Missing: " + ", ".join(m["skill"] for m in missing) + ".")
    if not is_eligible:
        expl.append("Some mandatory requirements are not met; see eligibility. A high score does not override eligibility.")
    expl.append("This score is advisory and does not predict a hiring decision.")

    snap = snapshot(student, opp, config, relations, semantic)
    return MatchOutput(
        total_score=round(total * 100, 1),
        required_score=_pct(required_score),
        preferred_score=_pct(preferred_score),
        proficiency_score=_pct(proficiency_score),
        education_score=_pct(education_score),
        preference_score=_pct(preference_score),
        applied_weights=applied_weights,
        details=details,
        matched_skills=matched,
        partial_matches=partial,
        missing_skills=missing,
        additional_skills=additional,
        is_eligible=is_eligible,
        eligibility_issues=issues,
        explanation=expl,
        algorithm_version=ALGORITHM_VERSION,
        semantic_used=semantic_used,
        input_hash=hash_snapshot(snap),
    )


def replay(snap: dict) -> MatchOutput:
    """Recompute a match from a stored snapshot (reproducibility)."""
    st = snap["student"]
    student = StudentIn(**{**st, "skills": [StudentSkillIn(**s) for s in st["skills"]]})
    op = snap["opportunity"]
    opp = OpportunityIn(**{**op, "requirements": [RequirementIn(**r) for r in op["requirements"]]})
    return compute_match(student, opp, Config(**snap["config"]), snap["relations"], snap["semantic"])
