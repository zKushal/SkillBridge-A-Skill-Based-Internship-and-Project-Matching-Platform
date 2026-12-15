from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.models import Opportunity
from tests.conftest import opportunity_payload, register_provider, register_student, verified_provider


def test_draft_allowed_but_publish_requires_verification(api_factory, outbox):
    prov = api_factory()
    p = register_provider(prov, outbox)
    r = prov.post(f"/organizations/{p['org_id']}/opportunities", json=opportunity_payload())
    assert r.status_code == 201, r.text
    o = r.json()
    assert o["status"] == "draft"
    # aliases normalized: "Basic Programming" -> Programming Fundamentals
    names = {s["name"] for s in o["skills"]}
    assert {"Python", "MySQL", "Programming Fundamentals", "Git"} == names
    r = prov.post(f"/organizations/{p['org_id']}/opportunities/{o['id']}/publish")
    assert r.status_code == 403 and r.json()["error"]["code"] == "organization_not_verified"
    assert api_factory().get(f"/opportunities/{o['id']}").status_code == 404  # drafts are not public


def test_publish_edit_pause_close_reopen(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    o = prov.post(base, json=opportunity_payload()).json()
    pub = prov.post(f"{base}/{o['id']}/publish").json()
    assert pub["status"] == "published"
    anon = api_factory()
    assert anon.get(f"/opportunities/{o['id']}").status_code == 200
    found = anon.get("/opportunity-search?q=Python").json()
    assert found["total"] == 1 and found["items"][0]["organization"]["is_verified"]
    # edit published listing: requirements change bumps version
    upd = opportunity_payload(title="Python Backend Internship")
    upd["skills"].append({"name": "REST APIs", "kind": "preferred", "importance": 2})
    r = prov.put(f"{base}/{o['id']}", json=upd).json()
    assert r["title"] == "Python Backend Internship" and r["requirements_version"] == 2
    assert prov.post(f"{base}/{o['id']}/pause").json()["status"] == "paused"
    assert anon.get("/opportunity-search").json()["total"] == 0
    assert prov.post(f"{base}/{o['id']}/reopen").json()["status"] == "published"
    assert prov.post(f"{base}/{o['id']}/close").json()["status"] == "closed"
    assert prov.post(f"{base}/{o['id']}/pause").status_code == 400  # invalid transition
    dup = prov.post(f"{base}/{o['id']}/duplicate").json()
    assert dup["status"] == "draft" and dup["title"].endswith("(copy)") and len(dup["skills"]) == 5
    assert prov.delete(f"{base}/{dup['id']}").status_code == 200
    assert prov.delete(f"{base}/{o['id']}").status_code == 400  # only drafts can be deleted


def test_expiry_job_and_no_applications_to_closed(api_factory, outbox, db):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    o = prov.post(base, json=opportunity_payload()).json()
    prov.post(f"{base}/{o['id']}/publish")
    db.execute(update(Opportunity).where(Opportunity.id == o["id"]).values(application_deadline=datetime.now(timezone.utc) - timedelta(minutes=1)))
    db.commit()
    stu = api_factory()
    register_student(stu, outbox)
    r = stu.post(f"/applications/opportunities/{o['id']}", json={"confirm": True, "answers": []})
    assert r.status_code == 409 and r.json()["error"]["code"] == "not_accepting_applications"
    from app.tasks.jobs import expire_opportunities

    assert expire_opportunities() == 1
    assert prov.get(f"{base}/{o['id']}").json()["status"] == "expired"
    assert prov.post(f"{base}/{o['id']}/reopen").status_code == 400  # needs a future deadline first


def test_publish_validation(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    o = prov.post(base, json=opportunity_payload(skills=[{"name": "Git", "kind": "preferred"}])).json()
    r = prov.post(f"{base}/{o['id']}/publish")
    assert r.status_code == 400 and "required skill" in str(r.json()["error"]["details"])
    bad = opportunity_payload(compensation_min=500, compensation_max=100)
    assert prov.post(base, json=bad).status_code == 422
    bad = opportunity_payload(work_arrangement="onsite", location=None, city=None, country=None)
    assert prov.post(base, json=bad).status_code == 422
    dup_alias = opportunity_payload(skills=[{"name": "JS", "kind": "required"}, {"name": "JavaScript", "kind": "required"}])
    assert prov.post(base, json=dup_alias).status_code == 400


def test_search_filters_and_sorting(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    a = prov.post(base, json=opportunity_payload(title="Remote React Developer", opportunity_type="full_time", work_arrangement="remote",
                                                  compensation_min=50000, compensation_max=70000,
                                                  skills=[{"name": "React", "kind": "required"}, {"name": "TypeScript", "kind": "preferred"}])).json()
    b = prov.post(base, json=opportunity_payload(compensation="unpaid")).json()
    for x in (a, b):
        prov.post(f"{base}/{x['id']}/publish")
    anon = api_factory()
    assert anon.get("/opportunity-search?work_arrangement=remote").json()["total"] == 1
    assert anon.get("/opportunity-search?group=internship").json()["items"][0]["id"] == b["id"]
    assert anon.get("/opportunity-search?paid=false").json()["items"][0]["id"] == b["id"]
    assert anon.get("/opportunity-search?required_skill=ReactJS").json()["items"][0]["id"] == a["id"]
    assert anon.get("/opportunity-search?preferred_skill=TS").json()["total"] == 1
    assert anon.get("/opportunity-search?salary_min=40000").json()["total"] == 1
    assert anon.get("/opportunity-search?sort=compensation").json()["items"][0]["id"] == a["id"]
    assert anon.get("/opportunity-search?q=Acme").json()["total"] == 2  # organization name search
    sug = anon.get("/opportunity-search/suggestions?q=Py").json()
    assert "Python" in sug["skills"]
    sim = anon.get(f"/opportunities/{b['id']}/similar").json()
    assert isinstance(sim, list)


def test_saved_opportunities_and_searches(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    o = prov.post(base, json=opportunity_payload()).json()
    prov.post(f"{base}/{o['id']}/publish")
    stu = api_factory()
    register_student(stu, outbox)
    assert stu.post(f"/opportunities/{o['id']}/save").status_code == 200
    assert stu.post(f"/opportunities/{o['id']}/save").status_code == 200  # idempotent
    assert [x["id"] for x in stu.get("/opportunities/saved").json()] == [o["id"]]
    stu.get("/opportunity-search?q=python")
    assert stu.get("/opportunity-search/history").json()[0]["query"] == "python"
    r = stu.post("/opportunity-search/saved-searches", json={"name": "Python jobs", "params": {"q": "python"}})
    assert r.status_code == 201
    assert len(stu.get("/opportunity-search/saved-searches").json()) == 1


def test_vacancy_skill_extraction_suggestions(api_factory, outbox):
    prov = api_factory()
    p = register_provider(prov, outbox)
    r = prov.post(f"/organizations/{p['org_id']}/opportunity-tools/extract-skills", json={
        "title": "Backend Intern",
        "description": "You must know Python and PostgreSQL. Experience with REST APIs is required. "
                       "Docker is a plus. Bachelor's degree in Computer Science. 1+ years of experience preferred.",
    }).json()
    req = {s["name"] for s in r["required_skills"]}
    pref = {s["name"] for s in r["preferred_skills"]}
    assert {"Python", "PostgreSQL", "REST API Development"} <= req
    assert "Docker" in pref
    assert r["min_education"] == "bachelor" and r["experience_level"] == "junior"
    assist = prov.post(f"/organizations/{p['org_id']}/opportunity-tools/assistant", json={
        "title": "Ninja", "description": "Short", "required_count": 0}).json()
    assert {s["field"] for s in assist["suggestions"]} >= {"title", "description", "skills"}
