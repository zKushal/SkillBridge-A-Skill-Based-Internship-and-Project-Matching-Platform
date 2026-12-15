"""Generate docs/API.md from the live OpenAPI schema so the endpoint list never drifts from the code.

Usage: python scripts/gen_api_docs.py [openapi_url_or_file]   (default http://localhost:8000/openapi.json)
"""
import json
import sys
import urllib.request
from pathlib import Path

src = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000/openapi.json"
spec = json.load(open(src)) if Path(src).exists() else json.load(urllib.request.urlopen(src))
groups: dict[str, list] = {}
for path, item in spec["paths"].items():
    for method, op in item.items():
        if method not in {"get", "post", "put", "patch", "delete"}:
            continue
        groups.setdefault((op.get("tags") or ["other"])[0], []).append((method.upper(), path, op.get("summary", "")))

out = [
    "# SkillBridge API reference",
    "",
    "Generated from the OpenAPI schema by `scripts/gen_api_docs.py`. The interactive version with request and response",
    "schemas is at **http://localhost:8000/docs** while the stack is running.",
    "",
    "## Conventions",
    "",
    "- Base path: `/api/v1`. The web app calls the API through its own origin (`/api/...` is proxied), so cookies stay first-party.",
    "- Authentication: HttpOnly session cookie `sb_session`. Every POST/PUT/PATCH/DELETE must send the value of the readable",
    "  `sb_csrf` cookie in the `X-CSRF-Token` header (double-submit CSRF protection).",
    "- Roles are always taken from the server-side session, never from the request body. Organization routes check that the",
    "  caller is an active member with the required organization role (Owner, HR Manager, Recruiter, Read-only).",
    "- Errors: `{\"error\": {\"code\": \"...\", \"message\": \"...\", \"details\": ...}}`. Validation errors (422) list",
    "  `[{\"field\": ..., \"message\": ...}]` in `details`.",
    "- Lists are paginated with `page` and `page_size` and return `{items, total, page, page_size}`.",
    "- Rate limits: login 10 attempts / 15 min, sensitive actions (registration, password reset, resend) 20 / hour.",
    "",
    f"{sum(len(v) for v in groups.values())} operations in {len(groups)} groups.",
    "",
]
for tag in sorted(groups):
    out += [f"## {tag}", "", "| Method | Path | Summary |", "|---|---|---|"]
    for m, p, s in sorted(groups[tag], key=lambda x: (x[1], x[0])):
        out.append(f"| {m} | `{p}` | {s} |")
    out.append("")
Path(__file__).resolve().parent.parent.joinpath("docs", "API.md").write_text("\n".join(out), encoding="utf-8")
print("docs/API.md written")
