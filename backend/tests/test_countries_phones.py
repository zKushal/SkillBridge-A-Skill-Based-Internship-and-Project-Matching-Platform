import re
from pathlib import Path

import pytest

from app.utils.countries import country_name, countries, normalize_phone
from tests.conftest import PASSWORD, otp_from, register_provider, register_student


@pytest.mark.parametrize("raw, stored", [
    ("+977 9812345678", "+977 9812345678"),
    ("+977-981-234-5678", "+977 9812345678"),
    ("+9779712345678", "+977 9712345678"),
    ("+91 98765 43210", "+91 9876543210"),
    ("+1 (201) 555-0123", "+1 2015550123"),
    ("+44 7400 123456", "+44 7400123456"),
    ("+1-268 4641234", "+1-268 4641234"),
])
def test_valid_phone_numbers_are_stored_in_one_form(raw, stored):
    assert normalize_phone(raw) == stored


@pytest.mark.parametrize("raw, message", [
    ("+977 9612345678", "Nepal numbers must start with 98 or 97"),
    ("+977 0112345678", "Nepal numbers must start with 98 or 97"),
    ("+977 981234567", "Nepal numbers must have 10 digits"),
    ("+977 98123456789", "Nepal numbers must have 10 digits"),
    ("+91 987654321", "India numbers must have 10 digits"),
    ("9812345678", "Enter the number with its country code"),
    ("+977 98abc45678", "Enter the number with its country code"),
    ("", "Enter your phone number"),
])
def test_invalid_phone_numbers_are_refused(raw, message):
    with pytest.raises(ValueError, match=message.replace("(", r"\(")):
        normalize_phone(raw)


def test_country_names_are_matched_to_the_list():
    assert country_name("nepal") == "Nepal"
    assert country_name("NP") == "Nepal"
    assert country_name("USA") == "United States"
    with pytest.raises(ValueError):
        country_name("Narnia")


def test_frontend_and_backend_use_the_same_country_list():
    frontend = Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "countries.ts"
    if not frontend.exists():  # the backend image does not contain the frontend
        pytest.skip("frontend not available")
    rows = []
    for m in re.finditer(r'\{ name: "([^"]+)", code: "([A-Z]{2})", flag: "[^"]*", dialCode: "([^"]+)", '
                         r'minDigits: (\d+), maxDigits: (\d+)([^}]*)\}', frontend.read_text(encoding="utf-8")):
        name, code, dial, lo, hi, rest = m.groups()
        row = {"code": code, "name": name, "dial": re.sub(r"\D", "", dial), "lengths": list(range(int(lo), int(hi) + 1))}
        if p := re.search(r"prefixes: \[([^\]]*)\]", rest):
            row["prefixes"] = re.findall(r'"(\d+)"', p.group(1))
        rows.append(row)
    assert rows == countries()


def test_registration_checks_phone_and_country(api, outbox):
    email = "phone-check@example.com"
    assert api.post("/auth/register/student/send-otp", json={"email": email}).status_code == 200
    base = {"full_name": "Phone Check", "email": email, "password": PASSWORD, "confirm_password": PASSWORD,
            "location": "Kathmandu", "accept_terms": True, "otp": otp_from(outbox, email)}
    r = api.post("/auth/register/student", json=base | {"phone": "+977 9612345678", "country": "Nepal"})
    assert r.status_code == 422 and "98 or 97" in r.text
    r = api.post("/auth/register/student", json=base | {"phone": "+977 9812345678", "country": "Atlantis"})
    assert r.status_code == 422 and "country" in r.text.lower()
    r = api.post("/auth/register/student", json=base | {"phone": "+977-9812345678", "country": "nepal"})
    assert r.status_code == 201, r.text
    assert r.json()["phone"] == "+977 9812345678" and r.json()["country"] == "Nepal"


def test_profile_and_organization_checks(api_factory, outbox):
    st = api_factory()
    register_student(st, outbox)
    assert st.put("/student-profiles/me", json={"country": "Atlantis"}).status_code == 422
    r = st.put("/student-profiles/me", json={"country": "nepal", "work_authorization_countries": ["nepal", "IN"]})
    assert r.status_code == 200 and r.json()["work_authorization_countries"] == ["Nepal", "India"]

    prov = api_factory()
    p = register_provider(prov, outbox)
    assert prov.patch(f"/organizations/{p['org_id']}", json={"city": None}).status_code == 422
    assert prov.patch(f"/organizations/{p['org_id']}", json={"contact_phone": "+977 5551234"}).status_code == 422
    r = prov.patch(f"/organizations/{p['org_id']}", json={"contact_phone": "+977 9800000003", "country": "nepal"})
    assert r.status_code == 200, r.text
