"""Dashboards and analytics endpoints: real aggregates, correct shapes, no crashes on empty or populated data."""
from tests.conftest import add_skills, register_student, verified_provider
from tests.test_applications import _apply, _published


def test_student_analytics_empty_and_populated(api, outbox):
    register_student(api, outbox)
    r = api.get("/analytics/student")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["applications_total"] == 0 and d["skill_growth"] == []
    add_skills(api, {"Python": "advanced", "SQL": "intermediate"})
    d = api.get("/analytics/student").json()
    assert d["skills_by_proficiency"]["advanced"] == 1 and d["skills_by_proficiency"]["intermediate"] == 1
    assert len(d["skill_growth"]) == 1 and d["skill_growth"][0]["added"] == 2
    assert "percent" in d["profile_completion"]


def test_profile_assistant_returns_suggestions_only(api, outbox):
    register_student(api, outbox)
    before = api.get("/student-profiles/me").json()
    r = api.get("/student-profiles/me/assistant")
    assert r.status_code == 200, r.text
    assert any(s["field"] == "headline" for s in r.json()["suggestions"])
    assert api.get("/student-profiles/me").json() == before  # nothing changed automatically


def test_org_and_admin_analytics_reflect_real_activity(api_factory, outbox):
    prov, p, admin = verified_provider(api_factory, outbox)
    org = p["org_id"]
    opp = _published(prov, org)
    stu = api_factory()
    register_student(stu, outbox, email="analytics-student@example.com")
    add_skills(stu, {"Python": "advanced", "MySQL": "intermediate"})
    assert stu.get(f"/opportunities/{opp['id']}").status_code == 200  # counts a view
    assert _apply(stu, opp).status_code == 201

    a = prov.get(f"/analytics/organizations/{org}")
    assert a.status_code == 200, a.text
    d = a.json()
    assert d["applications"] == 1 and d["opportunities"]["published"] == 1
    assert d["applications_by_status"].get("submitted") == 1
    assert any(s["skill"] == "Python" for s in d["applicant_skills"])

    s = admin.get("/admin/stats").json()
    assert s["applications"]["total"] >= 1 and s["organizations"]["verified"] >= 1
    an = admin.get("/admin/analytics")
    assert an.status_code == 200, an.text
    assert sum(x["count"] for x in an.json()["applications"]) >= 1
    assert admin.get("/admin/analytics", params={"start": "2020-01-01", "end": "2026-12-31"}).status_code == 400  # > 1 year
    ms = admin.get("/admin/matching/stats")
    assert ms.status_code == 200 and ms.json()["total"] >= 1
    # Students cannot read organization analytics
    assert stu.get(f"/analytics/organizations/{org}").status_code in (403, 404)


def test_public_stats(api):
    r = api.get("/stats/public")
    assert r.status_code == 200
    assert {"active_opportunities", "verified_organizations", "students"} <= set(r.json())
