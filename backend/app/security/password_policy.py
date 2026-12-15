import re

COMMON = {"password", "password1", "12345678", "123456789", "qwerty123", "skillbridge", "letmein1", "iloveyou"}


def validate_password_strength(password: str) -> str:
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long")
    if len(password) > 128:
        raise ValueError("Password must be at most 128 characters long")
    classes = sum(bool(re.search(p, password)) for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^A-Za-z0-9]"))
    if classes < 3:
        raise ValueError("Password must include at least three of: lowercase, uppercase, digit, symbol")
    if password.lower() in COMMON:
        raise ValueError("Password is too common")
    return password
