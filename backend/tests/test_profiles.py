from tests.conftest import add_skills, register_student, tiny_pdf, tiny_png


def test_profile_update_and_completion(api, outbox):
    register_student(api, outbox)
    before = api.get("/student-profiles/me/completion").json()
    r = api.put("/student-profiles/me", json={"headline": "CS student", "about": "I like building backend systems.",
                                              "city": "Kathmandu", "country": "Nepal",
                                              "github_url": "https://github.com/example"})
    assert r.status_code == 200, r.text
    assert r.json()["headline"] == "CS student"
    assert api.post("/education", json={"institution": "Tribhuvan University", "degree": "BSc CSIT",
                                        "level": "bachelor", "start_year": 2021, "is_current": True}).status_code == 201
    after = api.get("/student-profiles/me/completion").json()
    assert after["percent"] > before["percent"]
    # invalid URL rejected
    assert api.put("/student-profiles/me", json={"github_url": "not a url"}).status_code == 422
    # education validation: end before start
    assert api.post("/education", json={"institution": "TU", "degree": "BSc", "level": "bachelor",
                                        "start_year": 2022, "end_year": 2020}).status_code == 422


def test_profile_photo_upload_validates_type(api, outbox):
    register_student(api, outbox)
    ok = api.c.post("/api/v1/student-profiles/me/photo", files={"file": ("me.png", tiny_png(), "image/png")},
                    headers=api._h())
    assert ok.status_code == 200, ok.text
    bad = api.c.post("/api/v1/student-profiles/me/photo", files={"file": ("me.png", b"MZ\x90\x00 not an image", "image/png")},
                     headers=api._h())
    assert bad.status_code == 400


def test_skill_aliases_are_normalized_and_duplicates_rejected(api, outbox):
    register_student(api, outbox)
    r = api.post("/skills/me", json={"name": "JS", "proficiency": "intermediate"})
    assert r.status_code == 201, r.text
    s = r.json()
    assert s["name"] == "JavaScript" and s["entered_name"] == "JS"
    for variant in ("Javascript", "java script", "javascript"):
        r = api.post("/skills/me", json={"name": variant, "proficiency": "beginner"})
        assert r.status_code == 409, (variant, r.text)
    r = api.post("/skills/me", json={"name": "React.js", "proficiency": "beginner"}).json()
    assert r["name"] == "React"
    r = api.post("/skills/me", json={"name": "ML", "proficiency": "beginner"}).json()
    assert r["name"] == "Machine Learning"


def test_unknown_skill_creates_pending_suggestion(api, outbox):
    register_student(api, outbox)
    r = api.post("/skills/me", json={"name": "Quantum Basket Weaving", "proficiency": "beginner"})
    assert r.status_code == 201
    assert r.json()["resolution"] == "new"
    assert r.json()["name"] == "Quantum Basket Weaving"


def test_proficiency_edit_and_delete(api, outbox):
    register_student(api, outbox)
    add_skills(api, {"Python": "beginner"})
    sk = api.get("/skills/me").json()[0]
    r = api.patch(f"/skills/me/{sk['id']}", json={"proficiency": "advanced", "years_experience": 2})
    assert r.status_code == 200 and r.json()["proficiency"] == "advanced"
    assert api.delete(f"/skills/me/{sk['id']}").status_code == 200
    assert api.get("/skills/me").json() == []


def test_other_users_items_not_editable(api_factory, outbox):
    a, b = api_factory(), api_factory()
    register_student(a, outbox)
    register_student(b, outbox)
    add_skills(a, {"Python": "beginner"})
    sid = a.get("/skills/me").json()[0]["id"]
    assert b.patch(f"/skills/me/{sid}", json={"proficiency": "expert"}).status_code == 404
    assert b.delete(f"/skills/me/{sid}").status_code == 404


def test_resume_upload_parse_and_approve_skills(api, outbox):
    register_student(api, outbox)
    add_skills(api, {"Python": "intermediate"})
    pdf = tiny_pdf("Skills: Python, Django, PostgreSQL, Docker. Bachelor of Science in Computer Science.")
    r = api.c.post("/api/v1/resumes", files={"file": ("cv.pdf", pdf, "application/pdf")}, data={"title": "Main CV"},
                   headers=api._h())
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert r.json()["is_default"] is True
    res = next(x for x in api.get("/resumes").json() if x["id"] == rid)
    assert res["parse_status"] == "done", res
    found = {s["name"]: s for s in res["parsed_data"]["skills"]}
    assert {"Django", "PostgreSQL", "Docker"} <= set(found)
    # the student is told the CV was analysed (in the app), naming new skills but not ones already in the profile
    notes = api.get("/notifications").json()["items"]
    cv = next(n for n in notes if n["title"].startswith("Your CV was analysed"))
    assert "Django" in cv["body"] and "Python" not in cv["body"] and cv["link"] == "/student/resumes"
    # extracted skills are NOT added until approved
    assert {s["name"] for s in api.get("/skills/me").json()} == {"Python"}
    ok = api.post(f"/resumes/{rid}/approve-skills", json={"skill_ids": [found["Django"]["skill_id"], found["Python"]["skill_id"]]}).json()
    assert len(ok["added"]) == 1 and len(ok["skipped"]) == 1  # Python already present, not overwritten
    skills = {s["name"]: s for s in api.get("/skills/me").json()}
    assert skills["Python"]["proficiency"] == "intermediate" and skills["Django"]["source"] == "cv_extracted"


def test_resume_rejects_disguised_file(api, outbox):
    register_student(api, outbox)
    r = api.c.post("/api/v1/resumes", files={"file": ("cv.pdf", b"#!/bin/sh\nrm -rf /\n", "application/pdf")},
                   headers=api._h())
    assert r.status_code == 400
    r = api.c.post("/api/v1/resumes", files={"file": ("cv.exe", tiny_pdf(), "application/pdf")}, headers=api._h())
    assert r.status_code == 400


def test_visibility_and_preferences(api, outbox):
    register_student(api, outbox)
    r = api.put("/student-profiles/me/visibility", json={"visibility": "private", "show_resume_to_applied_orgs": False,
                                                         "searchable_by_providers": False})
    assert r.status_code == 200 and r.json()["visibility"] == "private"
    r = api.put("/student-profiles/me/preferences", json={"opportunity_types": ["internship"],
                                                          "work_arrangements": ["remote", "hybrid"],
                                                          "preferred_locations": ["Kathmandu"]})
    assert r.status_code == 200 and r.json()["opportunity_types"] == ["internship"]
    assert api.put("/student-profiles/me/preferences", json={"opportunity_types": ["astronaut"]}).status_code == 422


def test_docx_resume_is_parsed_into_suggestions(api, outbox):
    import io

    from docx import Document

    register_student(api, outbox)
    doc = Document()
    doc.add_heading("Fictional Candidate", 0)
    doc.add_paragraph("Skills: Python, React.js, SQL, Git")
    doc.add_paragraph("Education: Bachelor of Computer Engineering, Kathmandu University, 2020 - 2024")
    buf = io.BytesIO()
    doc.save(buf)
    r = api.c.post("/api/v1/resumes", files={"file": ("cv.docx", buf.getvalue(),
                   "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}, headers=api._h())
    assert r.status_code == 201, r.text
    res = next(x for x in api.get("/resumes").json() if x["id"] == r.json()["id"])
    assert res["parse_status"] in ("done", "partial"), res
    names = {s["name"] for s in res["parsed_data"]["skills"]}
    assert {"Python", "React", "SQL", "Git"} <= names  # React.js normalized to React
    assert api.get("/skills/me").json() == []  # nothing added without approval
