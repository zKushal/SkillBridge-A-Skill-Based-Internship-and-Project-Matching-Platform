"""Validation errors read as plain sentences, not pydantic's developer wording."""
from tests.conftest import register_student


def _errors(r):
    assert r.status_code == 422, r.text
    err = r.json()["error"]
    return err["message"], {d["field"]: d["message"] for d in err["details"]}


def test_empty_education_form_gets_friendly_messages(api, outbox):
    register_student(api, outbox)
    # What the profile page sends when the required boxes are left blank.
    message, fields = _errors(api.post("/education", json={
        "institution": None, "degree": None, "level": "bachelor", "start_year": None}))
    assert fields == {"institution": "Institution is required.", "degree": "Degree is required.",
                      "start_year": "Start year is required."}
    assert "Input should" not in message and "Institution is required." in message


def test_wrong_values_say_what_to_enter(api, outbox):
    register_student(api, outbox)
    _, fields = _errors(api.post("/education", json={
        "institution": "T", "degree": "BSc", "level": "wizard", "start_year": "twenty"}))
    assert fields["institution"] == "Institution must be at least 2 characters long."
    assert fields["level"] == "Please choose one of the options for level."
    assert fields["start_year"] == "Start year must be a year, like 2022."
    _, fields = _errors(api.post("/education", json={
        "institution": "TU", "degree": "BSc", "level": "bachelor", "start_year": 1900}))
    assert fields["start_year"] == "Start year must be 1950 or later."
    _, fields = _errors(api.put("/student-profiles/me", json={"github_url": "not a url"}))
    assert fields["github_url"] == "GitHub URL must be a full web address starting with https://"


def test_own_validator_messages_are_kept(api, outbox):
    register_student(api, outbox)
    message, _ = _errors(api.post("/education", json={
        "institution": "TU", "degree": "BSc", "level": "bachelor", "start_year": 2022, "end_year": 2020}))
    assert message == "End year must be after start year."


def test_registration_errors_are_friendly(api):
    _, fields = _errors(api.post("/auth/register/student", json={
        "full_name": "", "email": "not-an-email", "phone": "abc", "password": "short", "confirm_password": "x",
        "country": "Nepal", "location": "KTM", "accept_terms": False}))
    assert fields["full_name"] == "Full name is required."
    assert fields["email"] == "Please enter a valid email address, like name@example.com."
    for text in fields.values():
        assert "Input should" not in text and "Value error" not in text
