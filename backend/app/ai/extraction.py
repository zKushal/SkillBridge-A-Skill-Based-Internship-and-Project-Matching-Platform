"""Local, taxonomy-driven extraction from CVs and vacancy descriptions (no external AI service needed).

Results are *suggestions*: callers must show them to the user and require explicit approval before saving.
spaCy is used for sentence splitting when installed; otherwise a regex splitter is used.
"""
from __future__ import annotations

import io
import re
import uuid
from dataclasses import asdict, dataclass, field

from app.matching.normalizer import SkillIndex, normalize_text

# Short / ambiguous surface forms only count when written exactly like the canonical name (case-sensitive).
AMBIGUOUS = {"go", "r", "c", "swift", "rust", "spring", "express", "flask", "dart", "julia", "rest", "ruby",
             "scala", "excel", "word", "ember", "perl", "nest", "next", "chef", "puppet", "ant", "make"}
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#./\-]*")

EDU_PATTERNS = [
    (re.compile(r"\b(ph\.?d|doctorate|doctoral)\b", re.I), "doctorate"),
    (re.compile(r"\b(master'?s?|m\.?sc|m\.?tech|mba|m\.?e\.?|m\.?a\.?)\b", re.I), "master"),
    (re.compile(r"\b(bachelor'?s?|b\.?sc|b\.?tech|b\.?e\.?|bca|bit|bba|b\.?a\.?|undergraduate)\b", re.I), "bachelor"),
    (re.compile(r"\b(diploma)\b", re.I), "diploma"),
    (re.compile(r"\b(\+2|higher secondary|a[- ]levels?|grade 12|intermediate)\b", re.I), "higher_secondary"),
]
YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)(?:\s+of)?\s+(?:professional\s+|relevant\s+|work\s+)?experience", re.I)
PREFERRED_CUES = re.compile(r"\b(nice to have|preferred|is a plus|a plus|bonus|desirable|good to have|optional|advantage)\b", re.I)
REQUIRED_CUES = re.compile(r"\b(must|required|requirement|mandatory|essential|need to|should have|strong|proficien)\b", re.I)
CERT_LINE = re.compile(r"\b(certified|certificate|certification|credential)\b", re.I)
SECTION = re.compile(r"^\s*(education|experience|work experience|employment|projects?|skills|technical skills|certifications?|training|summary|profile|achievements)\s*:?\s*$", re.I)


def split_sentences(text: str) -> list[str]:
    try:
        import spacy  # type: ignore

        nlp = spacy.blank("en")
        nlp.add_pipe("sentencizer")
        return [s.text.strip() for s in nlp(text[:200000]).sents if s.text.strip()]
    except Exception:
        parts = re.split(r"(?<=[.!?])\s+|\n+|•|•|;", text)
        return [p.strip(" -*\t") for p in parts if p and p.strip(" -*\t")]


@dataclass
class SkillHit:
    skill_id: str
    name: str
    matched_text: str
    count: int = 1
    context: str = ""


@dataclass
class Extraction:
    skills: list[SkillHit] = field(default_factory=list)
    education: list[dict] = field(default_factory=list)
    experience: list[str] = field(default_factory=list)
    projects: list[str] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)
    years_experience: float | None = None
    unknown_terms: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    text_length: int = 0

    def to_dict(self) -> dict:
        return asdict(self)


def find_skills(text: str, index: SkillIndex) -> list[SkillHit]:
    forms = index.surface_forms()
    tokens = [(m.group(0), m.start()) for m in _TOKEN.finditer(text)]
    hits: dict[uuid.UUID, SkillHit] = {}
    i = 0
    while i < len(tokens):
        matched = False
        for n in (4, 3, 2, 1):
            if i + n > len(tokens):
                continue
            raw = " ".join(t for t, _ in tokens[i : i + n]).rstrip(".,/-")
            key = normalize_text(raw)
            sid = forms.get(key)
            if sid is None:
                continue
            canonical = index.names[sid]
            if key in AMBIGUOUS and raw != canonical:
                continue
            if len(key) <= 2 and not (raw == canonical or (raw.isupper() and len(raw) >= 2)):
                continue
            start = tokens[i][1]
            ctx = text[max(0, start - 60) : start + 60].replace("\n", " ").strip()
            h = hits.get(sid)
            if h:
                h.count += 1
            else:
                hits[sid] = SkillHit(str(sid), canonical, raw, 1, ctx)
            i += n
            matched = True
            break
        if not matched:
            i += 1
    return sorted(hits.values(), key=lambda h: (-h.count, h.name))


def education_levels(text: str) -> list[dict]:
    found = []
    for line in text.splitlines():
        for pat, level in EDU_PATTERNS:
            if pat.search(line):
                found.append({"level": level, "line": line.strip()[:200]})
                break
    seen, out = set(), []
    for f in found:
        if f["line"] not in seen:
            seen.add(f["line"])
            out.append(f)
    return out[:10]


def years_of_experience(text: str) -> float | None:
    vals = [int(m.group(1)) for m in YEARS.finditer(text)]
    return float(max(vals)) if vals else None


def _sections(text: str) -> dict[str, list[str]]:
    cur, out = "other", {}
    for line in text.splitlines():
        m = SECTION.match(line)
        if m:
            cur = m.group(1).lower()
            continue
        if line.strip():
            out.setdefault(cur, []).append(line.strip())
    return out


def extract_from_text(text: str, index: SkillIndex) -> Extraction:
    ex = Extraction(text_length=len(text))
    if len(text.strip()) < 50:
        ex.warnings.append("Very little text could be extracted. If this is a scanned PDF, OCR is required (optional module).")
    ex.skills = find_skills(text, index)
    ex.education = education_levels(text)
    ex.years_experience = years_of_experience(text)
    sec = _sections(text)
    for k, lines in sec.items():
        if "experience" in k or k == "employment":
            ex.experience = lines[:15]
        elif k.startswith("project"):
            ex.projects = lines[:15]
        elif k.startswith("certification") or k == "training":
            ex.certifications = lines[:15]
    if not ex.certifications:
        ex.certifications = [ln.strip()[:200] for ln in text.splitlines() if CERT_LINE.search(ln)][:10]
    return ex


def text_from_pdf(data: bytes) -> tuple[str, list[str]]:
    from pypdf import PdfReader

    warnings = []
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:
            return "", ["The PDF is password protected and could not be read."]
    pages = []
    for p in reader.pages[:30]:
        try:
            pages.append(p.extract_text() or "")
        except Exception:
            warnings.append("Some pages could not be read.")
    text = "\n".join(pages)
    if len(reader.pages) > 30:
        warnings.append("Only the first 30 pages were analysed.")
    if len(text.strip()) < 50:
        warnings.append("This PDF appears to be scanned (image-only). Text extraction is incomplete; OCR is an optional module.")
    return text, warnings


def text_from_docx(data: bytes) -> tuple[str, list[str]]:
    import docx  # python-docx

    d = docx.Document(io.BytesIO(data))
    parts = [p.text for p in d.paragraphs]
    for t in d.tables:
        for row in t.rows:
            parts.append(" | ".join(c.text for c in row.cells))
    return "\n".join(parts), []


def extract_document(data: bytes, content_type: str, index: SkillIndex) -> Extraction:
    if content_type == "application/pdf":
        text, warns = text_from_pdf(data)
    elif "wordprocessingml" in content_type:
        text, warns = text_from_docx(data)
    else:
        ex = Extraction()
        ex.warnings.append("Images cannot be parsed without the optional OCR module.")
        return ex
    ex = extract_from_text(text, index)
    ex.warnings = warns + [w for w in ex.warnings if w not in warns]
    return ex


def extract_vacancy(title: str, description: str, requirements: str | None, index: SkillIndex) -> dict:
    """Suggest required vs preferred skills, experience and education from vacancy text."""
    text = "\n".join(x for x in [title, description, requirements or ""] if x)
    required: dict[str, dict] = {}
    preferred: dict[str, dict] = {}
    for sent in split_sentences(text):
        hits = find_skills(sent, index)
        if not hits:
            continue
        target = preferred if PREFERRED_CUES.search(sent) and not REQUIRED_CUES.search(sent) else required
        for h in hits:
            if h.skill_id in required:
                continue
            target.setdefault(h.skill_id, {"skill_id": h.skill_id, "name": h.name, "evidence": sent[:200]})
    for k in list(preferred):
        if k in required:
            preferred.pop(k)
    edu = education_levels(text)
    order = ["higher_secondary", "diploma", "bachelor", "master", "doctorate"]
    min_edu = None
    if edu:
        min_edu = sorted((e["level"] for e in edu), key=order.index)[0]
    yrs = years_of_experience(text)
    exp_level = None
    if yrs is not None:
        exp_level = "senior" if yrs >= 5 else "mid" if yrs >= 3 else "junior" if yrs >= 1 else "entry"
    return {
        "required_skills": list(required.values()),
        "preferred_skills": list(preferred.values()),
        "min_education": min_edu,
        "education_evidence": [e["line"] for e in edu],
        "years_experience": yrs,
        "experience_level": exp_level,
        "note": "Suggestions only. Review and confirm each item before it is used for matching or publishing.",
    }
