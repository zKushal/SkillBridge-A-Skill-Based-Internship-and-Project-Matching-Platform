# How SkillBridge matching works

Algorithm version: **`hybrid-1.0`** (`backend/app/matching/engine.py`). Scores are advisory. A high score does not
mean a candidate is suitable, and a low score does not mean they are not. Organizations make the decisions.

## Inputs

- **Student**: canonical skills with proficiency (Beginner 1 to Expert 4) and whether each skill is *evidenced*
  (linked to a project, certification or experience entry), education level and fields, years of experience,
  certifications, preferred opportunity types, work arrangements and locations, willingness to relocate, country/city,
  self-declared work authorization.
- **Opportunity**: required and preferred skills (importance 1 to 5, optional minimum proficiency, optional
  "mandatory"), education/experience requirements, mandatory certifications, work authorization, on-site availability,
  arrangement, location and type.
- **Never used**: gender, age, religion, ethnicity, marital status, disability, photo or any other protected
  characteristic. The platform does not ask for them.

## Skill normalization

Before matching, every skill name is resolved to the taxonomy: exact name, then alias (for example `JS` → JavaScript,
`React.js` → React, `ML` → Machine Learning), then a conservative fuzzy match (RapidFuzz). Unknown names become
unapproved skills and appear in **Admin > Skills taxonomy > Suggestions** for review.

## Per-requirement credit

| Match type | Credit | Shown as |
|---|---|---|
| exact or alias | 1.0 | "Matched" |
| related skill (taxonomy relation) | `related_credit` (0.5) × relation strength | "Partial credit", never counted as exact |
| semantic similarity ≥ `semantic_threshold` (0.72) | `semantic_credit` (0.4) × similarity | "Partial credit", marked unverified |
| none | 0 | "Missing" |

Semantic similarity uses `paraphrase-multilingual-MiniLM-L12-v2` embeddings stored in pgvector. If the model is not
installed or not downloaded, this step is skipped and the explanation says so ("exact, alias and related-skill
matching").

## Score components (default weights, configurable in Admin > Matching & AI)

| Component | Weight | How it is computed |
|---|---|---|
| Required skills | 60 | importance-weighted average credit over required skills |
| Preferred skills | 15 | same, over preferred skills |
| Proficiency | 10 | over directly matched skills: student level ÷ requested level (max 1); self-reported skills count at 90% |
| Education & experience | 10 | minimum/preferred education level and minimum years of experience |
| Location & preferences | 5 | arrangement, location (or relocation) and opportunity type vs. the student's preferences |

**N/A handling**: a component that does not apply (for example the listing has no preferred skills, or the student has
not stated preferences) is marked N/A and its weight is redistributed proportionally across the remaining components.
The weights actually applied are stored and shown with every score.

Weights must add up to 100 and the required-skill weight cannot go below 30, so matching stays skill-based.

## Hard eligibility (separate from the score)

Mandatory skills (and their minimum proficiency), mandatory education level or field of study, mandatory
certifications, work authorization and on-site availability are checked separately. Each issue is reported as `unmet`
or `unknown` (missing information). A candidate with an `unmet` mandatory requirement is marked *not eligible*
whatever the score; eligibility is never folded into the number.

## Reproducibility and idempotency

Each result stores the algorithm version, the applied weights, the configuration id and a snapshot of the inputs with
a hash. Replaying the snapshot reproduces the same score (`reproducible: true` in the API). Recalculating with
unchanged inputs updates the same row rather than creating duplicates. Match notifications are de-duplicated per
student, opportunity and `match_version` (`hybrid-1.0:req<requirements version>`), so editing a listing's
requirements can notify again, but saving it unchanged cannot.

## When matches are recalculated

When an opportunity is published or its requirements change, when a student changes skills, education or preferences,
when an administrator changes weights or merges skills, and nightly (02:00 UTC) for all published opportunities.

Notifications follow the side that changed. A publication (or a requirements change) notifies each matching student
individually. A student-side change (profile, skills, approved CV skills, or **Refresh** on recommendations) sends one
summary notification and, with instant email alerts on, one `new_matches` email covering every opportunity the
student had not yet been told about, so a student who joins after opportunities were published still hears about
them. Both paths share the same history, so no opportunity is announced twice for the same `match_version`. The
nightly recalculation does not notify.
