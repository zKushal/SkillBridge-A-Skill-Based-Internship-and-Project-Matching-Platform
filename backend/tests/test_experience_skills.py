"""Skills are added automatically from Experience entries and matching follows."""
from sqlalchemy import select

from app.models import Notification
from tests.conftest import add_skills, opportunity_payload, register_student, verified_provider

EXP = {"organization": "Pixel Labs", "position": "Backend Developer Intern", "employment_type": "internship",
       "start_date": "2024-01-01", "end_date": "2024-12-31",
       "description": "Built REST APIs in Python with Django and PostgreSQL. Used Git and Docker daily."}


def _skills(api):
    return {s["name"]: s for s in api.get("/skills/me").json()}


def test_experience_adds_derived_skills_without_duplicates(api, outbox):
    register_student(api, outbox)
    add_skills(api, {"Python": "advanced"})
    r = api.post("/experience", json=EXP)
    assert r.status_code == 201, r.text
    added = {s["name"] for s in r.json()["added_skills"]}
    assert {"Django", "PostgreSQL", "Git", "Docker"} <= added
    assert "Python" not in added  # already in the profile
    mine = _skills(api)
    assert mine["Python"]["source"] == "manual" and mine["Python"]["proficiency"] == "advanced"  # untouched
    assert mine["Django"]["source"] == "experience"
    assert mine["Django"]["proficiency"] == "intermediate" and mine["Django"]["years_experience"] == 1.0
    assert any("Pixel Labs" in e for e in mine["Django"]["evidence"])
    # the detected skills are shown on the entry itself
    assert {"Django", "Docker"} <= {s["name"] for s in r.json()["skills"]}


def test_removed_derived_skill_is_not_re_added_by_same_entry(api, outbox):
    register_student(api, outbox)
    e = api.post("/experience", json=EXP).json()
    docker = _skills(api)["Docker"]
    assert api.delete(f"/skills/me/{docker['id']}").status_code == 200
    body = {**EXP, "skills": [s["name"] for s in e["skills"]], "description": EXP["description"] + " Also wrote tests."}
    r = api.put(f"/experience/{e['id']}", json=body)
    assert r.status_code == 200, r.text
    assert "Docker" not in _skills(api)
    assert r.json()["added_skills"] == []
    # a newly mentioned skill is added on edit
    body["description"] += " Built dashboards in React."
    r = api.put(f"/experience/{e['id']}", json=body)
    assert [s["name"] for s in r.json()["added_skills"]] == ["React"]


def test_deleting_experience_removes_only_unedited_derived_skills(api, outbox):
    register_student(api, outbox)
    e = api.post("/experience", json=EXP).json()
    git = _skills(api)["Git"]
    api.patch(f"/skills/me/{git['id']}", json={"proficiency": "advanced"})  # student keeps this one
    assert api.delete(f"/experience/{e['id']}").status_code == 200
    mine = _skills(api)
    assert "Django" not in mine and "Docker" not in mine
    assert mine["Git"]["source"] == "manual"


def test_experience_skills_trigger_match_notification(api_factory, outbox, db):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    o = prov.post(base, json=opportunity_payload()).json()
    assert prov.post(f"{base}/{o['id']}/publish").status_code == 200
    stu = api_factory()
    s = register_student(stu, outbox, name="Exp Student")
    exp = {**EXP, "description": "Wrote Python services backed by MySQL, plus some C and Git."}
    assert stu.post("/experience", json=exp).status_code == 201
    notes = db.scalars(select(Notification).where(Notification.user_id == s["id"], Notification.category == "match")).all()
    assert len(notes) == 1 and o["title"] in notes[0].title
