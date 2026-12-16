"""Turn pydantic validation errors into short messages a person can act on.

Pydantic's own wording ("Input should be a valid string") is written for developers.
Every API form goes through `friendly_message`, so a missing institution reads
"Institution is required." and a bad year reads "Start year must be a number, like 2022."
"""
from __future__ import annotations

import re
from typing import Any

# Words that should not simply be capitalised when a field name is turned into a label.
_WORDS = {
    "url": "URL", "urls": "URLs", "id": "ID", "ids": "IDs", "gpa": "GPA", "cv": "CV", "otp": "verification code",
    "github": "GitHub", "linkedin": "LinkedIn", "dob": "date of birth", "pan": "PAN", "vat": "VAT", "min": "minimum",
    "max": "maximum", "num": "number", "qty": "quantity",
}


def field_label(loc: tuple[Any, ...] | list[Any]) -> str:
    """("body", "education", 0, "start_year") -> "Start year"."""
    names = [p for p in loc if isinstance(p, str) and p not in ("body", "query", "path", "header", "cookie")]
    if not names:
        return ""
    words = [_WORDS.get(w.lower(), w.lower()) for w in re.split(r"[_\s]+", names[-1]) if w]
    text = " ".join(words)
    return text[:1].upper() + text[1:]


def _plural(n: Any, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _is_year(label: str) -> bool:
    return label.lower().endswith("year")


def _number(label: str, kind: str = "number") -> str:
    if _is_year(label):
        return f"{label} must be a year, like 2022."
    return f"{label} must be a whole number." if kind == "int" else f"{label} must be a number."


def friendly_message(err: dict[str, Any]) -> str:
    """Return a plain-language message for one pydantic error dict."""
    etype: str = err.get("type", "")
    ctx: dict[str, Any] = err.get("ctx") or {}
    raw_input = err.get("input")
    msg: str = err.get("msg", "")
    label = field_label(err.get("loc", ())) or "This field"
    empty = raw_input is None or (isinstance(raw_input, str) and not raw_input.strip())

    # Messages our own validators wrote are already meant for people.
    if etype in ("value_error", "assertion_error"):
        text = msg.removeprefix("Value error, ").removeprefix("Assertion failed, ")
        if "email address" in text:
            return "Please enter a valid email address, like name@example.com." if not empty else "Email is required."
        return text if text.endswith((".", "!", "?")) else text + "."

    if etype == "missing" or (empty and etype not in ("bool_type", "bool_parsing")):
        return f"{label} is required."

    if etype in ("string_type", "string_sub_type", "string_unicode"):
        return f"{label} must be text."
    if etype == "string_too_short":
        n = ctx.get("min_length", 1)
        return f"{label} is required." if n <= 1 else f"{label} must be at least {_plural(n, 'character')} long."
    if etype == "string_too_long":
        return f"{label} can be at most {_plural(ctx.get('max_length'), 'character')} long."
    if etype == "string_pattern_mismatch":
        return f"Please enter a valid {label.lower()}."

    if etype in ("int_parsing", "int_type", "int_from_float", "int_parsing_size"):
        return _number(label, "int")
    if etype in ("float_parsing", "float_type", "decimal_parsing", "decimal_type", "finite_number"):
        return _number(label)
    if etype in ("greater_than_equal", "greater_than", "less_than_equal", "less_than"):
        bound = ctx.get("ge", ctx.get("gt", ctx.get("le", ctx.get("lt"))))
        word = {"greater_than_equal": "at least", "greater_than": "more than",
                "less_than_equal": "at most", "less_than": "less than"}[etype]
        if _is_year(label):
            return {"at least": f"{label} must be {bound} or later.", "more than": f"{label} must be after {bound}.",
                    "at most": f"{label} must be {bound} or earlier.", "less than": f"{label} must be before {bound}."}[word]
        return f"{label} must be {word} {bound}."
    if etype in ("multiple_of",):
        return f"{label} must be a multiple of {ctx.get('multiple_of')}."

    if etype in ("bool_type", "bool_parsing"):
        return f"Please choose yes or no for {label.lower()}."
    if etype in ("enum", "literal_error"):
        return f"Please choose one of the options for {label.lower()}."

    if etype.startswith(("date", "datetime")):
        if "future" in etype:
            return f"{label} must be in the future."
        if "past" in etype:
            return f"{label} must be in the past."
        return f"Please enter a valid date for {label.lower()}."
    if etype.startswith("time"):
        return f"Please enter a valid time for {label.lower()}."

    if etype.startswith("url"):
        return f"{label} must be a full web address starting with https://"
    if etype.startswith("uuid"):
        return f"{label} is not valid. Please choose it again."

    if etype in ("too_short",):
        n = ctx.get("min_length", 1)
        return f"Please add at least {_plural(n, 'item')} to {label.lower()}."
    if etype in ("too_long",):
        return f"{label} can have at most {_plural(ctx.get('max_length'), 'item')}."
    if etype in ("list_type", "set_type", "tuple_type"):
        return f"{label} must be a list."
    if etype in ("dict_type", "model_type", "model_attributes_type"):
        return f"{label} is not in the right format."
    if etype == "extra_forbidden":
        return f"{label} is not something this form accepts."
    if etype == "json_invalid":
        return "We couldn't read what was sent. Please try again."

    # Unknown type: keep pydantic's text but put the field name in front of it.
    return f"{label}: {msg[:1].lower() + msg[1:]}" if msg else f"{label} is not valid."


def summary_message(messages: list[str]) -> str:
    """One line for the top of a form."""
    return " ".join(messages) if messages else "Some fields are invalid."
