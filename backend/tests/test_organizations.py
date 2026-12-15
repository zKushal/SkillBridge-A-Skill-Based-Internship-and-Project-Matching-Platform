from sqlalchemy import select

from app.models import AuditLog, Organization, OrganizationVerificationHistory
from tests.conftest import make_admin, register_provider, register_student, tiny_pdf, tiny_png, verified_provider


def test_verification_approval_workflow(api_factory, outbox, db):
    prov = api_factory()
    p = register_provider(prov, outbox)
    st = prov.get(f"/organization-verification/{p['org_id']}").json()
    assert st["status"] == "email_verified" and st["can_submit"] and not st["can_publish"]
    admin = api_factory()
    make_admin(admin)
    r = prov.post(f"/organization-verification/{p['org_id']}/submit", json={"note": "Ready"})
    assert r.status_code == 200 and r.json()["status"] == "under_review"
    assert any("Verification request" in m["subject"] for m in outbox)  # admins notified
    queue = admin.get("/admin/verification-requests").json()
    assert [q["organization_id"] for q in queue] == [p["org_id"]]
    detail = admin.get(f"/admin/organizations/{p['org_id']}").json()
    assert detail["documents"][0]["document_type"] == "registration_certificate"
    doc_url = detail["documents"][0]["url"]
    assert admin.c.get(doc_url).status_code == 200  # admin can review private documents
    # approve requires pending request, records reviewer + history, emails provider
    r = admin.post(f"/admin/organizations/{p['org_id']}/decision", json={"decision": "approve", "notes": "Valid"})
    assert r.json()["verification_status"] == "verified"
    hist = db.scalars(select(OrganizationVerificationHistory).where(
        OrganizationVerificationHistory.organization_id == p["org_id"])).all()
    assert [h.action for h in sorted(hist, key=lambda h: h.created_at)] == ["submitted", "approved"]
    assert all(h.actor_id for h in hist)
    assert any("is now verified" in m["subject"] for m in outbox if m["to"] == p["email"])
    assert db.scalar(select(AuditLog).where(AuditLog.action == "admin.organization.approve"))
    pub = api_factory().get("/organizations/public").json()
    assert pub[0]["is_verified"] is True


def test_rejection_requires_reason_and_allows_resubmission(api_factory, outbox):
    prov = api_factory()
    p = register_provider(prov, outbox)
    admin = api_factory()
    make_admin(admin)
    prov.post(f"/organization-verification/{p['org_id']}/submit", json={})
    r = admin.post(f"/admin/organizations/{p['org_id']}/decision", json={"decision": "reject"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "reason_required"
    r = admin.post(f"/admin/organizations/{p['org_id']}/decision", json={"decision": "reject", "reason": "Certificate unreadable"})
    assert r.json()["verification_status"] == "rejected"
    assert any("Certificate unreadable" in m["text"] for m in outbox if m["to"] == p["email"])
    # provider corrects: uploads a new document and resubmits
    files = {"file": ("new-cert.pdf", tiny_pdf("Clear certificate"), "application/pdf")}
    r = prov.c.post(f"/api/v1/organizations/{p['org_id']}/documents", data={"document_type": "registration_certificate"},
                    files=files, headers={"X-CSRF-Token": prov.c.cookies.get("sb_csrf")})
    assert r.status_code == 201, r.text
    assert prov.post(f"/organization-verification/{p['org_id']}/submit", json={"note": "Fixed"}).status_code == 200
    assert admin.post(f"/admin/organizations/{p['org_id']}/decision",
                      json={"decision": "request_corrections", "reason": "Add PAN document"}).json()["verification_status"] == "corrections_requested"
    assert prov.post(f"/organization-verification/{p['org_id']}/submit", json={}).status_code == 200
    assert admin.post(f"/admin/organizations/{p['org_id']}/decision", json={"decision": "approve"}).json()["verification_status"] == "verified"
    st = prov.get(f"/organization-verification/{p['org_id']}").json()
    assert len(st["requests"]) == 3 and st["can_publish"]


def test_cannot_submit_without_email_verification(api_factory, outbox):
    prov = api_factory()
    p = register_provider(prov, outbox, verify=False)
    r = prov.post(f"/organization-verification/{p['org_id']}/submit", json={})
    assert r.status_code == 403


def test_organization_isolation(api_factory, outbox):
    a = api_factory()
    pa = register_provider(a, outbox, org_name="Alpha Org")
    b = api_factory()
    pb = register_provider(b, outbox, org_name="Beta Org")
    for path in (f"/organizations/{pa['org_id']}", f"/organizations/{pa['org_id']}/documents",
                 f"/organizations/{pa['org_id']}/applications", f"/organization-members/{pa['org_id']}",
                 f"/organizations/{pa['org_id']}/opportunities"):
        assert b.get(path).status_code == 404, path
    assert b.patch(f"/organizations/{pa['org_id']}", json={"industry": "Hacked"}).status_code == 404
    # B cannot download A's registration document even with its file id
    docs = a.get(f"/organizations/{pa['org_id']}/documents").json()
    from app.database.session import SessionLocal
    from app.models import OrganizationDocument

    with SessionLocal() as s:
        file_id = s.get(OrganizationDocument, docs[0]["id"]).file_id
    assert b.get(f"/uploads/{file_id}").status_code == 404
    assert api_factory().get(f"/uploads/{file_id}").status_code == 404  # anonymous
    assert a.get(f"/uploads/{file_id}").status_code == 200


def test_member_invitations_and_roles(api_factory, outbox, db):
    owner = api_factory()
    p = register_provider(owner, outbox)
    r = owner.post(f"/organization-members/{p['org_id']}/invites", json={"email": "recruiter@example.com", "role": "recruiter"})
    assert r.status_code == 201
    from tests.conftest import token_from

    tok = token_from(outbox, "invite", "recruiter@example.com")
    rec = api_factory()
    info = rec.get(f"/organization-invites/lookup?token={tok}").json()
    assert info["organization"] == "Acme Software Pvt Ltd" and info["role"] == "recruiter"
    r = rec.post("/organization-invites/register", json={"token": tok, "full_name": "Rita Recruiter", "password": "Recru1ter!Pass",
                                                          "confirm_password": "Recru1ter!Pass"})
    assert r.status_code == 201, r.text
    members = owner.get(f"/organization-members/{p['org_id']}").json()
    assert {m["role"] for m in members} == {"owner", "recruiter"}
    # recruiters cannot manage members or documents
    assert rec.post(f"/organization-members/{p['org_id']}/invites", json={"email": "x@example.com", "role": "hr_manager"}).status_code == 403
    assert rec.patch(f"/organizations/{p['org_id']}", json={"industry": "X"}).status_code == 403
    # owner cannot remove the last owner
    own = next(m for m in members if m["role"] == "owner")
    assert owner.delete(f"/organization-members/{p['org_id']}/{own['id']}").status_code == 400


def test_invalid_document_upload_rejected(api_factory, outbox):
    prov = api_factory()
    p = register_provider(prov, outbox)
    h = {"X-CSRF-Token": prov.c.cookies.get("sb_csrf")}
    bad = [("evil.pdf", b"MZ\x90\x00 not a pdf", "application/pdf"), ("script.exe", b"MZ", "application/octet-stream"),
           ("fake.png", tiny_pdf(), "image/png"), ("empty.pdf", b"", "application/pdf")]
    for name, data, ctype in bad:
        r = prov.c.post(f"/api/v1/organizations/{p['org_id']}/documents", data={"document_type": "supporting"},
                        files={"file": (name, data, ctype)}, headers=h)
        assert r.status_code == 400, (name, r.text)


def test_suspend_pauses_opportunities(api_factory, outbox, db):
    from tests.conftest import opportunity_payload

    prov, p, admin = verified_provider(api_factory, outbox)
    o = prov.post(f"/organizations/{p['org_id']}/opportunities", json=opportunity_payload()).json()
    assert prov.post(f"/organizations/{p['org_id']}/opportunities/{o['id']}/publish").json()["status"] == "published"
    r = admin.post(f"/admin/organizations/{p['org_id']}/decision", json={"decision": "suspend", "reason": "Fraud reports"})
    assert r.json()["verification_status"] == "suspended"
    assert prov.get(f"/organizations/{p['org_id']}/opportunities/{o['id']}").json()["status"] == "paused"
    assert api_factory().get(f"/opportunities/{o['id']}").status_code == 404
