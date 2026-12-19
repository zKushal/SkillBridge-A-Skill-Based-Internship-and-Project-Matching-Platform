"""Certificate image/PDF uploads on student certifications: validation, preview, replace, remove, privacy."""
from tests.conftest import register_student, tiny_pdf, tiny_png


def _cert(api) -> str:
    r = api.post("/certifications", json={"name": "AWS Cloud Practitioner", "issuer": "AWS", "kind": "certification"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def _upload(api, cid, name, data, ctype):
    return api.post(f"/certifications/{cid}/file", files={"file": (name, data, ctype)})


def test_certificate_image_upload_preview_replace_and_remove(api, outbox):
    register_student(api, outbox)
    cid = _cert(api)

    r = _upload(api, cid, "aws-cert.png", tiny_png(), "image/png")
    assert r.status_code == 200, r.text
    body = r.json()
    first = body["file_id"]
    assert body["file_name"] == "aws-cert.png" and body["file_content_type"] == "image/png"
    assert body["file_has_preview"] is True and body["file_size_bytes"] > 0
    assert api.get(f"/uploads/{first}?thumb=true").status_code == 200

    # Replace with a PDF: the old image is gone, the list shows the new file.
    r = _upload(api, cid, "aws-cert.pdf", tiny_pdf(), "application/pdf")
    assert r.status_code == 200, r.text
    second = r.json()["file_id"]
    assert second != first and r.json()["file_has_preview"] is False
    assert api.get(f"/uploads/{first}").status_code == 404
    listed = api.get("/certifications").json()
    assert listed[0]["file_id"] == second and listed[0]["file_name"] == "aws-cert.pdf"

    # Remove the file but keep the certification.
    r = api.delete(f"/certifications/{cid}/file")
    assert r.status_code == 200 and r.json()["file_id"] is None
    assert api.get(f"/uploads/{second}").status_code == 404
    assert api.get("/certifications").json()[0]["name"] == "AWS Cloud Practitioner"


def test_certificate_webp_photo_is_accepted(api, outbox):
    import io

    from PIL import Image

    register_student(api, outbox)
    cid = _cert(api)
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 120, 40)).save(buf, "WEBP")
    r = _upload(api, cid, "photo-of-cert.webp", buf.getvalue(), "image/webp")
    assert r.status_code == 200, r.text
    assert r.json()["file_content_type"] == "image/webp" and r.json()["file_has_preview"] is True


def test_certificate_upload_rejects_wrong_types(api, outbox):
    register_student(api, outbox)
    cid = _cert(api)
    assert _upload(api, cid, "cert.gif", b"GIF89a....", "image/gif").status_code == 400
    assert _upload(api, cid, "cert.png", b"MZ\x90\x00 not an image", "image/png").status_code == 400
    # Word files are not certificates: images or PDF only.
    assert _upload(api, cid, "cert.docx", b"PK\x03\x04", "application/octet-stream").status_code == 400
    assert _upload(api, cid, "cert.png", b"", "image/png").status_code == 400


def test_certificate_file_is_private_to_its_owner(api_factory, outbox):
    a, b = api_factory(), api_factory()
    register_student(a, outbox)
    register_student(b, outbox)
    cid = _cert(a)
    fid = _upload(a, cid, "c.png", tiny_png(), "image/png").json()["file_id"]
    assert b.get(f"/uploads/{fid}").status_code == 404
    assert _upload(b, cid, "c.png", tiny_png(), "image/png").status_code == 404
    assert b.delete(f"/certifications/{cid}/file").status_code == 404
    assert a.get(f"/uploads/{fid}").status_code == 200
