"""Integration tests: matching runs on publication / profile change, notifications are deduplicated."""
from sqlalchemy import func, select

from app.models import EmailLog, MatchingResult, MatchNotificationHistory, Notification
from tests.conftest import add_skills, opportunity_payload, register_student, verified_provider


def _publish(prov, org_id, **over):
    base = f"/organizations/{org_id}/opportunities"
    o = prov.post(base, json=opportunity_payload(**over)).json()
    assert prov.post(f"{base}/{o['id']}/publish").status_code == 200
    return o


def _match_emails(outbox, to):
    return [m for m in outbox if m["to"] == to and "match" in m["subject"].lower()]


def test_publication_triggers_matching_and_single_notification(api_factory, outbox, db):
    good, weak = api_factory(), api_factory()
    g = register_student(good, outbox, name="Good Match")
    w = register_student(weak, outbox, name="Weak Match")
    add_skills(good, {"Python": "intermediate", "MySQL": "intermediate", "C": "beginner", "Git": "beginner"})
    add_skills(weak, {"Photoshop": "advanced"})
    prov, p, _ = verified_provider(api_factory, outbox)
    outbox.clear()
    o = _publish(prov, p["org_id"])

    # matching results exist for both students; only the good match is notified
    rows = {r.student_id: r for r in db.scalars(select(MatchingResult).where(MatchingResult.opportunity_id == o["id"]))}
    assert len(rows) >= 1
    good_row = next(r for r in rows.values() if str(r.student_id) == str(g["id"]))
    assert good_row.total_score >= 60 and good_row.is_eligible
    assert len(_match_emails(outbox, g["email"])) == 1
    assert _match_emails(outbox, w["email"]) == []
    assert good.get("/notifications/unread-count").json()["count"] >= 1

    # recommendations endpoint shows it with explanation
    rec = good.get("/recommendations").json()
    assert rec["total"] == 1 and rec["items"][0]["match"]["score"] == good_row.total_score
    exp = good.get(f"/matching/opportunities/{o['id']}").json()
    assert exp["reproducible"] is True
    assert {d["skill"] for d in exp["details"]} == {"Python", "MySQL", "Programming Fundamentals", "Git"}
    assert "advisory" in exp["notice"]

    # edits that do not change requirements, pause/reopen and recompute do not re-send
    base = f"/organizations/{p['org_id']}/opportunities/{o['id']}"
    prov.put(base, json=opportunity_payload(title="Python Developer Internship 2027"))
    prov.post(f"{base}/pause")
    prov.post(f"{base}/reopen")
    good.post("/recommendations/refresh")
    assert len(_match_emails(outbox, g["email"])) == 1
    hist = db.scalar(select(func.count()).select_from(MatchNotificationHistory).where(
        MatchNotificationHistory.opportunity_id == o["id"], MatchNotificationHistory.channel == "in_app"))
    assert hist == 1
    assert db.scalar(select(func.count()).select_from(EmailLog).where(EmailLog.to_email == g["email"],
                                                                     EmailLog.template == "new_match")) == 1


def test_preferences_suppress_match_email(api_factory, outbox):
    stu = api_factory()
    s = register_student(stu, outbox)
    add_skills(stu, {"Python": "intermediate", "MySQL": "intermediate"})
    assert stu.put("/notifications/preferences", json={"match_alerts_enabled": True, "internship_alerts": False}).status_code == 200
    prov, p, _ = verified_provider(api_factory, outbox)
    outbox.clear()
    _publish(prov, p["org_id"])
    assert _match_emails(outbox, s["email"]) == []
    # results still computed, just not emailed
    assert stu.get("/recommendations").json()["total"] == 1


def test_min_score_preference(api_factory, outbox):
    stu = api_factory()
    s = register_student(stu, outbox)
    add_skills(stu, {"Python": "beginner"})
    stu.put("/notifications/preferences", json={"min_match_score": 95})
    prov, p, _ = verified_provider(api_factory, outbox)
    outbox.clear()
    _publish(prov, p["org_id"])
    assert _match_emails(outbox, s["email"]) == []


def test_profile_change_recalculates_existing_matches(api_factory, outbox, db):
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _publish(prov, p["org_id"])
    stu = api_factory()
    s = register_student(stu, outbox)
    add_skills(stu, {"Python": "beginner"})
    first = db.scalar(select(MatchingResult.total_score).where(MatchingResult.student_id == s["id"],
                                                               MatchingResult.opportunity_id == o["id"]))
    add_skills(stu, {"MySQL": "advanced", "Git": "intermediate"})
    db.expire_all()
    second = db.scalar(select(MatchingResult.total_score).where(MatchingResult.student_id == s["id"],
                                                                MatchingResult.opportunity_id == o["id"]))
    assert first is not None and second > first
    # exactly one row per (student, opportunity): recomputation is idempotent
    assert db.scalar(select(func.count()).select_from(MatchingResult).where(
        MatchingResult.student_id == s["id"], MatchingResult.opportunity_id == o["id"])) == 1


def test_requirement_change_allows_one_new_notification(api_factory, outbox):
    stu = api_factory()
    s = register_student(stu, outbox)
    add_skills(stu, {"Python": "advanced", "MySQL": "advanced", "Git": "advanced", "Docker": "advanced", "C": "beginner"})
    prov, p, _ = verified_provider(api_factory, outbox)
    outbox.clear()
    o = _publish(prov, p["org_id"])
    assert len(_match_emails(outbox, s["email"])) == 1
    upd = opportunity_payload()
    upd["skills"].append({"name": "Docker", "kind": "required", "importance": 3})
    prov.put(f"/organizations/{p['org_id']}/opportunities/{o['id']}", json=upd)
    assert len(_match_emails(outbox, s["email"])) == 2


def test_provider_candidates_respect_visibility(api_factory, outbox):
    visible, hidden = api_factory(), api_factory()
    register_student(visible, outbox, name="Visible Student")
    register_student(hidden, outbox, name="Hidden Student")
    for c in (visible, hidden):
        add_skills(c, {"Python": "intermediate", "MySQL": "intermediate"})
    hidden.put("/student-profiles/me/visibility", json={"visibility": "private", "searchable_by_providers": False})
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _publish(prov, p["org_id"])
    r = prov.get(f"/organizations/{p['org_id']}/opportunities/{o['id']}/matching-candidates?min_score=0").json()
    names = {c["full_name"] for c in r["items"]}
    assert "Visible Student" in names and "Hidden Student" not in names
    for c in r["items"]:
        assert "email" not in c and "phone" not in c


def test_in_app_notification_read_flow(api_factory, outbox, db):
    stu = api_factory()
    register_student(stu, outbox)
    add_skills(stu, {"Python": "intermediate", "MySQL": "intermediate"})
    prov, p, _ = verified_provider(api_factory, outbox)
    _publish(prov, p["org_id"])
    items = stu.get("/notifications").json()["items"]
    assert items and not items[0]["read"]
    assert stu.post(f"/notifications/{items[0]['id']}/read").status_code == 200
    assert stu.post("/notifications/read-all").status_code == 200
    assert stu.get("/notifications/unread-count").json()["count"] == 0
    # cannot mark another user's notification
    other = api_factory()
    register_student(other, outbox)
    assert other.post(f"/notifications/{items[0]['id']}/read").status_code == 404
    assert db.scalar(select(func.count()).select_from(Notification)) >= 1


def test_student_who_joins_after_publication_is_notified_once(api_factory, outbox, db):
    """Matches found from the student's side (new profile / skills / approved CV skills) are announced too."""
    prov, p, _ = verified_provider(api_factory, outbox)
    o = _publish(prov, p["org_id"])
    late = api_factory()
    s = register_student(late, outbox, name="Late Joiner")
    outbox.clear()
    add_skills(late, {"Python": "intermediate", "MySQL": "intermediate", "C": "beginner", "Git": "beginner"})

    notes = db.scalars(select(Notification).where(Notification.user_id == s["id"], Notification.category == "match")).all()
    assert len(notes) == 1 and o["title"] in notes[0].title
    emails = [m for m in outbox if m["to"] == s["email"] and "your profile" in m["subject"]]
    assert len(emails) == 1 and o["title"] in emails[0]["text"]
    assert db.scalar(select(func.count()).select_from(MatchNotificationHistory).where(
        MatchNotificationHistory.student_id == s["id"], MatchNotificationHistory.channel == "in_app")) == 1

    # more profile changes, a manual refresh, and a later re-publication pass of the same listing do not repeat it
    add_skills(late, {"Docker": "beginner"})
    late.post("/recommendations/refresh")
    from app.matching.service import match_opportunity

    match_opportunity(db, o["id"], notify_students=True)
    db.expire_all()
    assert db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == s["id"], Notification.category == "match")) == 1
    assert len([m for m in outbox if m["to"] == s["email"] and "match" in m["subject"].lower()]) == 1


def test_student_side_matches_respect_email_preferences(api_factory, outbox, db):
    prov, p, _ = verified_provider(api_factory, outbox)
    _publish(prov, p["org_id"])
    stu = api_factory()
    s = register_student(stu, outbox)
    stu.put("/notifications/preferences", json={"email_enabled": False})
    outbox.clear()
    add_skills(stu, {"Python": "intermediate", "MySQL": "intermediate"})
    # in-app notification only
    assert db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == s["id"], Notification.category == "match")) == 1
    assert [m for m in outbox if m["to"] == s["email"]] == []
