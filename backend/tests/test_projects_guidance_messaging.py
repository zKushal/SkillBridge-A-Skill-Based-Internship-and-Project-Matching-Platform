from tests.conftest import add_skills, opportunity_payload, register_provider, register_student, verified_provider


# ----------------------------------------------------------------- skill gap & roadmap
def test_skill_gap_for_career_path(api, outbox):
    register_student(api, outbox)
    add_skills(api, {"Python": "intermediate", "Git": "beginner", "MySQL": "beginner"})
    paths = api.get("/skill-gap/career-paths").json()
    assert any(p["key"] == "backend-developer" for p in paths)
    gap = api.post("/skill-gap", json={"career_path": "backend-developer"}).json()
    acquired = {a["skill"] for a in gap["acquired"]}
    missing = {m["skill"] for m in gap["missing"]}
    assert {"Python", "Git"} <= acquired
    assert "REST API Development" in missing and "Python" not in missing
    assert 0 < gap["coverage"] < 100
    assert gap["priorities"][0]["priority"] == "high"
    # MySQL is related to SQL -> partial, not acquired
    assert "SQL" in {p["skill"] for p in gap["partial"]} and "SQL" not in acquired
    assert api.post("/skill-gap", json={"career_path": "astronaut"}).status_code in (400, 404)


def test_learning_roadmap_orders_prerequisites_first(api, outbox):
    register_student(api, outbox)
    r = api.post("/skill-gap/roadmap", json={"career_path": "frontend-developer"}).json()
    order = [s["skill"] for s in r["roadmap"]["steps"]]
    assert order and set(order) >= {"HTML", "JavaScript", "React"}
    assert order.index("JavaScript") < order.index("React")
    assert all(s["practice_tasks"] and s["mini_project"] for s in r["roadmap"]["steps"])


def test_skill_gap_against_opportunity(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    o = prov.post(base, json=opportunity_payload()).json()
    prov.post(f"{base}/{o['id']}/publish")
    stu = api_factory()
    register_student(stu, outbox)
    add_skills(stu, {"Python": "beginner"})
    gap = stu.post("/skill-gap", json={"opportunity_ids": [o["id"]]}).json()
    assert {m["skill"] for m in gap["missing"]} >= {"MySQL", "Git"}


# ----------------------------------------------------------------- project ideas
def test_project_idea_generation_and_saving(api, outbox):
    register_student(api, outbox)
    add_skills(api, {"Python": "intermediate", "SQL": "beginner"})
    r = api.post("/project-ideas/generate", json={"skills": ["Python"], "domain": "education"}).json()
    assert set(r["levels"]) == {"beginner", "intermediate", "advanced"}
    all_ideas = [i for lvl in r["levels"].values() for i in lvl]
    assert all_ideas and r["llm_used"] is False
    idea = all_ideas[0]
    for key in ("title", "problem_statement", "technologies", "development_steps", "expected_outcome"):
        assert idea[key]
    saved = api.post(f"/project-ideas/{idea['id']}/save").json()
    assert saved["saved_status"] == "saved" if "saved_status" in saved else True
    assert api.patch(f"/project-ideas/{idea['id']}/save", json={"status": "in_progress"}).status_code == 200
    assert [i["id"] for i in api.get("/project-ideas/saved").json()] == [idea["id"]]
    assert api.delete(f"/project-ideas/{idea['id']}/save").status_code == 200
    assert api.get("/project-ideas/saved").json() == []
    listing = api.get("/project-ideas", params={"difficulty": "beginner"}).json()
    assert listing["total"] >= 1


def test_profile_assistant_gives_actionable_suggestions(api, outbox):
    register_student(api, outbox)
    r = api.get("/student-profiles/me/assistant").json()
    assert r["suggestions"] and all("suggestion" in s or "message" in s for s in r["suggestions"])


# ----------------------------------------------------------------- project collaboration
def _project(owner, **kw):
    d = {"kind": "student_team", "title": "Campus Lost & Found", "difficulty": "beginner",
         "description": "A web app for students to report and find lost items on campus.", "skills": ["React", "Python"],
         "max_contributors": 1}
    d.update(kw)
    r = owner.post("/project-opportunities", json=d)
    assert r.status_code == 201, r.text
    return r.json()


def test_student_project_join_flow(api_factory, outbox):
    owner, a, b = api_factory(), api_factory(), api_factory()
    register_student(owner, outbox, name="Owner")
    register_student(a, outbox, name="Applicant A")
    register_student(b, outbox, name="Applicant B")
    p = _project(owner)
    assert {s["name"] for s in p["skills"]} >= {"React", "Python"}
    browse = a.get("/project-opportunities").json()
    assert any(x["id"] == p["id"] for x in browse["items"])
    ra = a.post(f"/project-opportunities/{p['id']}/apply", json={"motivation": "I want to learn React with a team."})
    assert ra.status_code == 201
    assert a.post(f"/project-opportunities/{p['id']}/apply", json={"motivation": "Again, please let me in."}).status_code == 409
    rb = b.post(f"/project-opportunities/{p['id']}/apply", json={"motivation": "I can help with Python APIs."})
    # only the owner sees and decides on requests
    assert a.get(f"/project-opportunities/{p['id']}/applications").status_code == 404
    apps = owner.get(f"/project-opportunities/{p['id']}/applications").json()
    assert len(apps) == 2
    assert owner.post(f"/project-opportunities/{p['id']}/applications/{ra.json()['id']}", json={"decision": "accept"}).status_code == 200
    # contributor limit (1) reached
    r = owner.post(f"/project-opportunities/{p['id']}/applications/{rb.json()['id']}", json={"decision": "accept"})
    assert r.status_code == 400
    detail = owner.get(f"/project-opportunities/{p['id']}").json()
    assert {m["full_name"] for m in detail["members"]} == {"Owner", "Applicant A"}


def test_unverified_org_cannot_publish_project(api_factory, outbox):
    prov = api_factory()
    p = register_provider(prov, outbox)
    r = prov.post("/project-opportunities", json={
        "organization_id": p["org_id"], "kind": "software", "title": "Open data portal", "difficulty": "advanced",
        "description": "Build a portal that publishes municipal open data sets."})
    assert r.status_code == 403
    r = prov.post("/project-opportunities", json={
        "organization_id": p["org_id"], "kind": "software", "title": "Open data portal", "difficulty": "advanced",
        "description": "Build a portal that publishes municipal open data sets.", "status": "draft"})
    assert r.status_code == 201


# ----------------------------------------------------------------- messaging
def test_messaging_requires_application_and_supports_block_and_report(api_factory, outbox):
    prov, p, _ = verified_provider(api_factory, outbox)
    base = f"/organizations/{p['org_id']}/opportunities"
    o = prov.post(base, json=opportunity_payload()).json()
    prov.post(f"{base}/{o['id']}/publish")
    o = prov.get(f"{base}/{o['id']}").json()
    stu = api_factory()
    s = register_student(stu, outbox)
    # student cannot message before applying
    assert stu.post("/conversations", json={"organization_id": p["org_id"], "body": "Hi"}).status_code == 403
    answers = [{"question_id": q["id"], "answer": "Interested"} for q in o["questions"]]
    stu.post(f"/applications/opportunities/{o['id']}", json={"confirm": True, "answers": answers})
    c = stu.post("/conversations", json={"organization_id": p["org_id"], "body": "Hello, any update?"})
    assert c.status_code == 201, c.text
    cid = c.json()["id"]
    r = prov.post(f"/messages/{cid}", json={"body": "We will reply this week."})
    assert r.status_code == 201
    msgs = stu.get(f"/conversations/{cid}/messages").json()
    bodies = [m["body"] for m in msgs["messages"]]
    assert bodies == ["Hello, any update?", "We will reply this week."]
    # outsiders cannot read
    other = api_factory()
    register_student(other, outbox)
    assert other.get(f"/conversations/{cid}/messages").status_code == 404
    # report and block
    assert stu.post(f"/conversations/{cid}/report", json={"reason": "spam"}).status_code == 201
    assert stu.post(f"/conversations/{cid}/block").status_code == 200
    assert prov.post(f"/messages/{cid}", json={"body": "Hello?"}).status_code in (403, 409)
