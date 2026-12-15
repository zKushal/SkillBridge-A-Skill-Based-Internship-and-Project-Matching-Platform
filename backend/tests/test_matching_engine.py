"""Unit tests for the pure matching engine (no database)."""
import numpy as np
import pytest

from app.matching import semantic
from app.matching.engine import (
    ALGORITHM_VERSION,
    Config,
    OpportunityIn,
    RequirementIn,
    StudentIn,
    StudentSkillIn,
    compute_match,
    replay,
    snapshot,
)

PY, SQL, MYSQL, GIT, REACT, JS, DOCKER, FUND = "py", "sql", "mysql", "git", "react", "js", "docker", "fund"


def stu(*skills, **kw):
    return StudentIn(user_id="u1", skills=[StudentSkillIn(*s) if isinstance(s, tuple) else s for s in skills], **kw)


def opp(*reqs, **kw):
    return OpportunityIn(opportunity_id="o1", opportunity_type=kw.pop("opportunity_type", "internship"),
                         requirements=list(reqs), **kw)


def req(sid, name, kind="required", importance=3, **kw):
    return RequirementIn(sid, name, kind, importance, **kw)


def test_exact_match_full_required_score():
    r = compute_match(stu((PY, "Python", 3)), opp(req(PY, "Python")))
    assert r.required_score == 100.0
    assert r.details[0].match_type == "exact"
    assert r.missing_skills == []


def test_alias_match_is_reported_as_alias_with_full_credit():
    s = StudentSkillIn(JS, "JavaScript", 3, entered_name="JS")
    r = compute_match(stu(s), opp(req(JS, "JavaScript")))
    d = r.details[0]
    assert d.match_type == "alias" and d.credit == 1.0
    assert "recognised as JavaScript" in d.note


def test_related_skill_gets_partial_credit_only():
    r = compute_match(stu((MYSQL, "MySQL", 3)), opp(req(SQL, "SQL")), relations={SQL: {MYSQL: 0.9}})
    d = r.details[0]
    assert d.match_type == "related"
    assert d.credit == pytest.approx(0.45)
    assert r.required_score == 45.0
    assert r.partial_matches and r.matched_skills == []


def test_missing_skill_scores_zero_and_is_listed():
    r = compute_match(stu((PY, "Python", 3)), opp(req(PY, "Python"), req(DOCKER, "Docker")))
    assert r.required_score == 50.0
    assert [m["skill"] for m in r.missing_skills] == ["Docker"]


def test_importance_weighting():
    r = compute_match(stu((PY, "Python", 3)), opp(req(PY, "Python", importance=4), req(GIT, "Git", importance=1)))
    assert r.required_score == 80.0


def test_proficiency_below_requirement_reduces_proficiency_score():
    hi = compute_match(stu(StudentSkillIn(PY, "Python", 3, evidenced=True)), opp(req(PY, "Python", min_proficiency=3)))
    lo = compute_match(stu(StudentSkillIn(PY, "Python", 1, evidenced=True)), opp(req(PY, "Python", min_proficiency=3)))
    assert hi.proficiency_score == 100.0
    assert lo.proficiency_score == pytest.approx(33.3, abs=0.1)
    assert lo.details[0].proficiency_met is False


def test_self_reported_skill_counts_less_than_evidenced():
    ev = compute_match(stu(StudentSkillIn(PY, "Python", 3, evidenced=True)), opp(req(PY, "Python")))
    sr = compute_match(stu(StudentSkillIn(PY, "Python", 3)), opp(req(PY, "Python")))
    assert ev.proficiency_score > sr.proficiency_score
    assert sr.details[0].evidence == "self_reported"


def test_no_preferred_skills_weight_is_redistributed():
    r = compute_match(stu((PY, "Python", 3)), opp(req(PY, "Python")))
    assert r.preferred_score is None
    assert r.applied_weights["preferred_skills"] == 0.0
    assert sum(r.applied_weights.values()) == pytest.approx(100.0, abs=0.05)
    # only required + proficiency apply here: 60 / 70 and 10 / 70
    assert r.applied_weights["required_skills"] == pytest.approx(85.71, abs=0.01)


def test_spec_example_python_internship():
    """Spec example: Python + MySQL + Programming Fundamentals required, Git preferred."""
    student = stu(StudentSkillIn(PY, "Python", 3), StudentSkillIn(MYSQL, "MySQL", 2), StudentSkillIn("c", "C", 2))
    o = opp(req(PY, "Python", importance=5), req(MYSQL, "MySQL", importance=4), req(FUND, "Programming Fundamentals"),
            req(GIT, "Git", kind="preferred", importance=2))
    r = compute_match(student, o, relations={FUND: {"c": 0.8}})
    assert [d.match_type for d in r.details] == ["exact", "exact", "related", "missing"]
    assert r.preferred_score == 0.0
    assert 50 < r.total_score < 90
    assert r.additional_skills == []


def test_mandatory_skill_missing_makes_ineligible_regardless_of_score():
    o = opp(req(PY, "Python", importance=5), req(DOCKER, "Docker", importance=1, mandatory=True))
    r = compute_match(stu(StudentSkillIn(PY, "Python", 4, evidenced=True)), o)
    assert r.total_score > 70
    assert not r.is_eligible
    assert any("Docker" in i.message for i in r.eligibility_issues)


def test_education_mandatory_unknown_vs_unmet():
    o = opp(req(PY, "Python"), min_education_rank=4, education_mandatory=True)
    unknown = compute_match(stu((PY, "Python", 3)), o)
    unmet = compute_match(stu((PY, "Python", 3), education_rank=2), o)
    ok = compute_match(stu((PY, "Python", 3), education_rank=4), o)
    assert unknown.is_eligible and unknown.eligibility_issues[0].status == "unknown"
    assert not unmet.is_eligible
    assert ok.is_eligible and ok.education_score == 100.0


def test_location_preference_and_onsite_requirement():
    o = opp(req(PY, "Python"), work_arrangement="onsite", city="Pokhara", country="Nepal", onsite_required=True)
    far = compute_match(stu((PY, "Python", 3), city="Kathmandu", country="Nepal", preferred_arrangements=["remote"]), o)
    local = compute_match(stu((PY, "Python", 3), city="Pokhara", country="Nepal", preferred_arrangements=["onsite"]), o)
    reloc = compute_match(stu((PY, "Python", 3), city="Kathmandu", country="Nepal", willing_to_relocate=True), o)
    assert not far.is_eligible and local.is_eligible and reloc.is_eligible
    assert local.preference_score == 100.0 and far.preference_score < 50


def test_semantic_partial_credit_respects_threshold():
    o = opp(req("ml", "Machine Learning"))
    s = stu(("dl", "Deep Learning", 3))
    below = compute_match(s, o, semantic={"ml": {"dl": 0.60}})
    above = compute_match(s, o, semantic={"ml": {"dl": 0.85}})
    assert below.details[0].match_type == "missing" and not below.semantic_used
    assert above.details[0].match_type == "semantic" and above.semantic_used
    assert above.details[0].credit == pytest.approx(0.34)


def test_related_preferred_over_weaker_semantic():
    o = opp(req(SQL, "SQL"))
    r = compute_match(stu((MYSQL, "MySQL", 3)), o, relations={SQL: {MYSQL: 1.0}}, semantic={SQL: {MYSQL: 0.9}})
    assert r.details[0].match_type == "related" and r.details[0].credit == 0.5


def test_no_requirements_does_not_crash_and_is_zero_skill_score():
    r = compute_match(stu((PY, "Python", 3)), opp())
    assert r.required_score is None and r.proficiency_score is None
    assert r.additional_skills == ["Python"]
    assert 0 <= r.total_score <= 100


def test_custom_weights_change_total():
    s, o = stu((PY, "Python", 3)), opp(req(PY, "Python"), req(GIT, "Git", kind="preferred"))
    a = compute_match(s, o, Config())
    b = compute_match(s, o, Config(required_weight=80, preferred_weight=5, proficiency_weight=5,
                                   education_weight=5, preference_weight=5))
    assert b.total_score > a.total_score


def test_deterministic_and_reproducible_via_snapshot():
    s = stu(StudentSkillIn(PY, "Python", 3), StudentSkillIn(MYSQL, "MySQL", 2), city="Kathmandu", country="Nepal")
    o = opp(req(PY, "Python", importance=5), req(SQL, "SQL"), city="Kathmandu", country="Nepal")
    rel = {SQL: {MYSQL: 0.9}}
    a, b = compute_match(s, o, relations=rel), compute_match(s, o, relations=rel)
    assert a.to_dict() == b.to_dict()
    again = replay(snapshot(s, o, Config(), rel, {}))
    assert again.total_score == a.total_score and again.input_hash == a.input_hash
    assert a.algorithm_version == ALGORITHM_VERSION


def test_input_change_changes_hash():
    o = opp(req(PY, "Python"))
    assert compute_match(stu((PY, "Python", 3)), o).input_hash != compute_match(stu((PY, "Python", 2)), o).input_hash


def test_protected_characteristics_are_not_inputs():
    fields = set(StudentIn.__dataclass_fields__)
    for banned in ("gender", "age", "date_of_birth", "religion", "caste", "ethnicity", "marital_status", "disability", "photo"):
        assert banned not in fields


def test_score_bounds():
    s = stu(*[(f"s{i}", f"S{i}", 4) for i in range(5)], education_rank=6, city="X", country="Y",
            preferred_arrangements=["onsite"], preferred_types=["internship"])
    o = opp(*[req(f"s{i}", f"S{i}") for i in range(5)], city="X", country="Y", min_education_rank=3)
    r = compute_match(s, o)
    assert 0 <= r.total_score <= 100
    assert r.total_score >= 95  # perfect apart from self-reported factor


class FakeProvider:
    name = "fake"
    dim = 4

    def encode(self, texts):
        out = []
        for t in texts:
            v = np.array([len(t) % 7 + 1, t.count("a") + 1, t.count("e") + 1, 1.0])
            out.append(v / np.linalg.norm(v))
        return np.array(out)


def test_semantic_provider_unavailable_falls_back(monkeypatch):
    semantic.set_provider(None, status="unavailable")
    assert semantic.get_provider() is None
    assert semantic.status()["status"] in ("unavailable", "disabled")
    # engine still works with no semantic map
    r = compute_match(stu((PY, "Python", 3)), opp(req(PY, "Python")), semantic=None)
    assert r.total_score > 0 and not r.semantic_used


def test_fake_provider_cosine():
    p = FakeProvider()
    m = semantic.cosine_matrix(p.encode(["python", "java"]), p.encode(["python"]))
    assert m.shape == (2, 1) and m[0, 0] == pytest.approx(1.0)
