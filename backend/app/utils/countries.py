"""Countries, calling codes and phone number rules.

``countries.json`` is the backend copy of the list in ``frontend/src/lib/countries.ts`` (a test checks they match):
each entry has the country name, its ISO code, its calling code (digits only, so "+1-268" is "1268"), the allowed
number of digits after the calling code and, for Nepal, the allowed starting digits (98 or 97).

Phone numbers are stored as ``+<calling code> <digits>``, for example ``+977 9812345678``.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from pydantic import AfterValidator

_FILE = Path(__file__).with_name("countries.json")

# Common ways of writing a country that are not its listed name.
_ALIASES = {
    "usa": "United States", "us": "United States", "u.s.": "United States", "u.s.a.": "United States",
    "united states of america": "United States", "america": "United States",
    "uk": "United Kingdom", "u.k.": "United Kingdom", "great britain": "United Kingdom", "britain": "United Kingdom",
    "england": "United Kingdom", "scotland": "United Kingdom", "wales": "United Kingdom",
    "uae": "United Arab Emirates", "south korea": "South Korea", "korea": "South Korea",
    "türkiye": "Turkey", "czechia": "Czech Republic", "côte d'ivoire": "Ivory Coast", "cote d'ivoire": "Ivory Coast",
    "burma": "Myanmar",
    "russian federation": "Russia", "viet nam": "Vietnam", "holland": "Netherlands",
}


@lru_cache
def countries() -> list[dict[str, Any]]:
    return json.loads(_FILE.read_text(encoding="utf-8"))


@lru_cache
def _by_name() -> dict[str, dict[str, Any]]:
    out = {c["name"].casefold(): c for c in countries()}
    out.update({c["code"].casefold(): c for c in countries()})
    for alias, name in _ALIASES.items():
        if name.casefold() in out:
            out[alias] = out[name.casefold()]
    return out


@lru_cache
def _by_dial() -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for c in countries():
        out.setdefault(c["dial"], []).append(c)
    return out


def find_country(name: str | None) -> dict[str, Any] | None:
    if not name:
        return None
    return _by_name().get(re.sub(r"\s+", " ", name.strip()).casefold())


def country_name(value: str) -> str:
    """Return the listed name of a country, accepting any letter case, the ISO code or a common alias."""
    c = find_country(value)
    if not c:
        raise ValueError("Select a country from the list")
    return c["name"]


def _length_text(lengths: list[int]) -> str:
    lengths = sorted(lengths)
    if len(lengths) == 1:
        return f"{lengths[0]} digits"
    if lengths == list(range(lengths[0], lengths[-1] + 1)):
        return f"{lengths[0]} to {lengths[-1]} digits"
    return ", ".join(map(str, lengths[:-1])) + f" or {lengths[-1]} digits"


def phone_problem(country: dict[str, Any], digits: str) -> str | None:
    if not digits:
        return "Enter your phone number"
    if not digits.isdigit():
        return "Use digits only"
    prefixes = country.get("prefixes")
    if prefixes and not digits.startswith(tuple(prefixes)):
        return f"{country['name']} numbers must start with {' or '.join(prefixes)}"
    if len(digits) not in country["lengths"]:
        return f"{country['name']} numbers must have {_length_text(country['lengths'])}"
    return None


def normalize_phone(value: str) -> str:
    """Check a phone number such as "+977 9812345678" and return it in that form.

    The number must start with + and a calling code; the rest must have the number of digits allowed for that country.
    """
    v = (value or "").strip()
    if not v:
        raise ValueError("Enter your phone number")
    if not re.fullmatch(r"\+[0-9()\-.\s]+", v):
        raise ValueError("Enter the number with its country code, for example +977 9812345678")
    digits = re.sub(r"\D", "", v)
    first_problem = None
    # Longest calling code first, so "+1-268 ..." (Antigua) is tried before "+1 ..." (United States).
    for n in (4, 3, 2, 1):
        for c in _by_dial().get(digits[:n], []):
            rest = digits[n:]
            problem = phone_problem(c, rest)
            if problem is None:
                dial = c["dial"]
                shown = f"+{dial[0]}-{dial[1:]}" if len(dial) == 4 and dial.startswith("1") else f"+{dial}"
                return f"{shown} {rest}"
            first_problem = first_problem or problem
    raise ValueError(first_problem or "Unknown country code")


def _optional_phone(v: str | None) -> str | None:
    return None if v is None else normalize_phone(v)


def _optional_country(v: str | None) -> str | None:
    return None if v is None else country_name(v)


# Field types for request schemas.
PhoneNumber = Annotated[str, AfterValidator(normalize_phone)]
CountryName = Annotated[str, AfterValidator(country_name)]
OptionalPhoneNumber = Annotated[str | None, AfterValidator(_optional_phone)]
OptionalCountryName = Annotated[str | None, AfterValidator(_optional_country)]
