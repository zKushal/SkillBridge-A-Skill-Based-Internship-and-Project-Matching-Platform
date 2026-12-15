from datetime import datetime, timedelta, timezone

from tests.conftest import (
    add_skills,
    opportunity_payload,
    register_provider,
    register_student,
    tiny_pdf,
    verified_provider,
)


def _published(prov, org_id, **over):
    base = f"/organizations/{org_id}/opportunities"
    o = prov.post(base, json=opportunity_payload(**over)).json()
    r = prov.post(f"{base}/{o['id']}/publish")
    assert r.status_code == 200, r.text
    return prov.get(f"{base}/{o['id']}").json()


def _apply(stu, o, **kw):
    answers = [{"question_id": q["id"], "answer": "I enjoy backend work."} for q in o["questions"]]
    return stu.post(f"/applications/opportunities/{o['id']}", json={"confirm": True, "answers": answers, **kw})


def _upload_resume(stu):
    r = stu.c.post("/api/v1/resumes", files={"file": ("cv.pdf", tiny_pdf("Python MySQL"), "application/pdf")},
                   data={"parse": "false"}, headers=stu._h())
    assert r.status_code == 201, r.text
    return r.json()


def test_full_application_workflow(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    org = p["org_id"]
    o = _published(prov, org)
    stu = api_factory()
    s = register_student(stu, outbox, name="Asha Student")
    add_skills(stu, {"Python": "intermediate", "MySQL": "beginner"})
    resume = _upload_resume(stu)

    # missing required answer
    r = stu.post(f"/applications/opportunities/{o['id']}", json={"confirm": True, "answers": []})
    assert r.status_code == 400 and r.json()["error"]["code"] == "missing_answers"
    # must confirm
    assert stu.post(f"/applications/opportunities/{o['id']}", json={"confirm": False}).status_code == 422

    outbox.clear()
    r = _apply(stu, o, resume_id=resume["id"], cover_letter="Hello")
    assert r.status_code == 201, r.text
    app_ = r.json()
    assert app_["status"] == "submitted" and app_["match_score_at_submission"] is not None
    subjects = [m["subject"] for m in outbox]
    assert any("submitted" in x.lower() for x in subjects)
    assert any(m["to"] == p["email"] for m in outbox)  # provider was emailed

    # duplicate blocked
    dup = _apply(stu, o)
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "duplicate_application"

    # provider list + detail marks viewed
    lst = prov.get(f"/organizations/{org}/applications").json()
    assert lst["total"] == 1 and lst["items"][0]["student"]["full_name"] == "Asha Student"
    det = prov.get(f"/organizations/{org}/applications/{app_['id']}").json()
    assert det["status"] == "viewed"
    assert det["resume"] and det["match"]["total_score"] is not None
    # resume download allowed for the org via the application context
    assert prov.get(det["resume"]["download_url"].removeprefix("/api/v1")).status_code == 200
    # but not without application context, and not for anonymous users
    assert prov.get(f"/uploads/{resume['file_id']}").status_code == 404
    assert api_factory().get(det["resume"]["download_url"].removeprefix("/api/v1")).status_code == 404

    # private note never visible to student
    assert prov.post(f"/organizations/{org}/applications/{app_['id']}/notes", json={"note": "Strong SQL"}).status_code == 201
    mine = stu.get(f"/applications/mine/{app_['id']}").json()
    assert "notes" not in mine and "Strong SQL" not in str(mine)

    # shortlist -> interview
    outbox.clear()
    r = prov.post(f"/application-status/{org}/{app_['id']}", json={"status": "shortlisted"})
    assert r.status_code == 200 and r.json()["status"] == "shortlisted"
    assert any("update" in m["subject"].lower() for m in outbox)
    outbox.clear()
    when = (datetime.now(timezone.utc) + timedelta(days=3)).replace(microsecond=0)
    r = prov.post(f"/interviews/organizations/{org}", json={
        "application_id": app_["id"], "title": "Technical interview", "interview_type": "online",
        "scheduled_at": when.isoformat(), "meeting_link": "https://meet.example.com/abc",
        "internal_notes": "Ask about SQL joins"})
    assert r.status_code == 201, r.text
    iv = r.json()
    assert any("interview" in m["subject"].lower() for m in outbox)
    assert stu.get(f"/applications/mine/{app_['id']}").json()["status"] == "interview_scheduled"
    st_iv = stu.get("/interviews/mine").json()
    assert len(st_iv) == 1 and "internal_notes" not in st_iv[0]
    assert stu.post(f"/interviews/mine/{iv['id']}/respond", json={"response": "confirm"}).status_code == 200

    # invalid transition
    r = prov.post(f"/application-status/{org}/{app_['id']}", json={"status": "submitted"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_transition"
    # provider cannot withdraw on behalf of student
    assert prov.post(f"/application-status/{org}/{app_['id']}", json={"status": "withdrawn"}).status_code == 400

    # student withdraws; interviews cancelled; can re-apply afterwards
    r = stu.post(f"/applications/mine/{app_['id']}/withdraw", json={"reason": "Accepted elsewhere"})
    assert r.status_code == 200 and r.json()["status"] == "withdrawn"
    assert prov.get(f"/interviews/organizations/{org}").json()[0]["status"] == "cancelled"
    assert _apply(stu, o).status_code == 201

    # CSV export
    csv = prov.get(f"/organizations/{org}/applications/export")
    assert csv.status_code == 200 and "Asha Student" in csv.text


def test_reject_with_reason_visible_to_student(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _published(prov, p["org_id"])
    stu = api_factory()
    register_student(stu, outbox)
    a = _apply(stu, o).json()
    r = prov.post(f"/application-status/{p['org_id']}/{a['id']}", json={"status": "rejected", "rejection_reason": "Position filled"})
    assert r.status_code == 200
    mine = stu.get(f"/applications/mine/{a['id']}").json()
    assert mine["status"] == "rejected" and mine["rejection_reason"] == "Position filled" and not mine["can_withdraw"]


def test_cross_org_access_denied(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _published(prov, p["org_id"])
    stu = api_factory()
    register_student(stu, outbox)
    a = _apply(stu, o).json()
    other = api_factory()
    q = register_provider(other, outbox, org_name="Other Org Pvt Ltd")
    # other org cannot see p's applications, neither via its own org id nor p's org id
    assert other.get(f"/organizations/{q['org_id']}/applications/{a['id']}").status_code == 404
    assert other.get(f"/organizations/{p['org_id']}/applications").status_code == 404
    assert other.post(f"/application-status/{p['org_id']}/{a['id']}", json={"status": "shortlisted"}).status_code == 404
    assert other.post(f"/application-status/{q['org_id']}/{a['id']}", json={"status": "shortlisted"}).status_code == 404
    # another student cannot see or withdraw it
    s2 = api_factory()
    register_student(s2, outbox)
    assert s2.get(f"/applications/mine/{a['id']}").status_code == 404
    assert s2.post(f"/applications/mine/{a['id']}/withdraw", json={}).status_code == 404
    # students cannot use provider endpoints
    assert stu.get(f"/organizations/{p['org_id']}/applications").status_code in (403, 404)


def test_resume_hidden_when_consent_withdrawn(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _published(prov, p["org_id"])
    stu = api_factory()
    register_student(stu, outbox)
    resume = _upload_resume(stu)
    a = _apply(stu, o, resume_id=resume["id"], share_resume=False).json()
    det = prov.get(f"/organizations/{p['org_id']}/applications/{a['id']}").json()
    assert det["resume"] is None
    assert prov.get(f"/uploads/{resume['file_id']}?application_id={a['id']}").status_code == 404


def test_cannot_apply_with_someone_elses_resume(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _published(prov, p["org_id"])
    a, b = api_factory(), api_factory()
    register_student(a, outbox)
    register_student(b, outbox)
    r = _upload_resume(a)
    assert _apply(b, o, resume_id=r["id"]).status_code == 400


def test_providers_cannot_apply(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _published(prov, p["org_id"])
    assert _apply(prov, o).status_code == 403
