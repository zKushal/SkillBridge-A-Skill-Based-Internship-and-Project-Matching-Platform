"""Email templates. Each returns (subject, html, text). All user-supplied values are HTML-escaped."""
from __future__ import annotations

from html import escape
from typing import Any, Callable

from app.core.config import settings

Tmpl = Callable[[dict[str, Any]], tuple[str, str, str]]


def _wrap(title: str, paragraphs: list[str], cta: tuple[str, str] | None = None, footer: str | None = None) -> str:
    body = "".join(f'<p style="margin:0 0 14px;line-height:1.55">{p}</p>' for p in paragraphs)
    button = ""
    if cta:
        button = (
            f'<p style="margin:22px 0"><a href="{escape(cta[1])}" style="background:#4338ca;color:#fff;'
            f'padding:11px 20px;border-radius:8px;text-decoration:none;font-weight:600">{escape(cta[0])}</a></p>'
            f'<p style="font-size:12px;color:#64748b">If the button does not work, copy this link: {escape(cta[1])}</p>'
        )
    foot = footer or "You received this email because you have an account on SkillBridge."
    return (
        '<div style="font-family:Segoe UI,Arial,sans-serif;background:#f8fafc;padding:24px">'
        '<div style="max-width:560px;margin:auto;background:#fff;border:1px solid #e2e8f0;border-radius:12px;padding:28px;color:#0f172a">'
        '<div style="font-weight:700;font-size:18px;color:#4338ca;margin-bottom:18px">SkillBridge</div>'
        f'<h1 style="font-size:20px;margin:0 0 16px">{escape(title)}</h1>{body}{button}'
        f'<hr style="border:none;border-top:1px solid #e2e8f0;margin:22px 0"><p style="font-size:12px;color:#64748b">{escape(foot)}</p>'
        "</div></div>"
    )


def _text(title: str, lines: list[str], cta: tuple[str, str] | None = None) -> str:
    out = [title, ""] + lines
    if cta:
        out += ["", f"{cta[0]}: {cta[1]}"]
    return "\n".join(out) + "\n\n-- SkillBridge"


def _simple(subject: str, title: str, lines: list[str], cta: tuple[str, str] | None = None) -> tuple[str, str, str]:
    return subject, _wrap(title, [escape(x) for x in lines], cta), _text(title, lines, cta)


def url(path: str) -> str:
    return settings.FRONTEND_URL.rstrip("/") + path


def verify_email(c):
    return _simple(
        "Verify your SkillBridge email address",
        f"Welcome to SkillBridge, {c['name']}",
        ["Please confirm your email address to activate your account. This link expires in 48 hours."],
        ("Verify email", c["link"]),
    )


def registration_otp(c):
    code = str(c["code"])
    title = "Your SkillBridge verification code"
    lines = [
        "Use this code to confirm your email address and finish creating your student account:",
        f"It expires in {c['minutes']} minutes. If you did not try to register on SkillBridge, ignore this email.",
    ]
    html = _wrap(title, [escape(lines[0]),
                         f'<span style="display:inline-block;font-size:30px;letter-spacing:8px;font-weight:700;'
                         f'font-family:Consolas,monospace;background:#eef2ff;color:#312e81;padding:10px 18px;'
                         f'border-radius:8px">{escape(code)}</span>',
                         escape(lines[1])],
                 footer="You received this email because someone entered this address on the SkillBridge registration form.")
    text = _text(title, [lines[0], "", f"    {code}", "", lines[1]])
    return "Your SkillBridge verification code", html, text  # code stays out of the subject: subjects are logged


def new_matches(c):
    items = c["matches"]
    lines = [f"- {m['title']} ({m['org']}) – {m['score']}%" for m in items]
    more = c.get("more", 0)
    if more:
        lines.append(f"...and {more} more in the app.")
    return _simple(
        f"{c['count']} opportunit{'y matches' if c['count'] == 1 else 'ies match'} your profile",
        f"Hi {c['name']}, we found {c['count']} match{'' if c['count'] == 1 else 'es'} for your skills",
        ["We compared the skills on your profile and CV with open opportunities. Your best matches:"]
        + lines + ["Scores are advisory and based on your profile; they do not guarantee selection."],
        ("View your matches", url("/student/recommendations")),
    )


def welcome_student(c):
    return _simple(
        "Welcome to SkillBridge",
        f"Hi {c['name']}, your student account is ready",
        ["Complete your profile, add your skills and upload a CV to receive personalised opportunity matches."],
        ("Complete your profile", url("/student/onboarding")),
    )


def welcome_provider(c):
    return _simple(
        "Your organization registration was received",
        f"Hi {c['name']}, thank you for registering {c['org']}",
        [
            "Verify your email, then submit your organization for review from the provider dashboard.",
            "Administrators review registration documents before publishing privileges are granted. "
            "Email verification alone does not establish that an organization is legally genuine.",
        ],
        ("Open provider dashboard", url("/provider/verification")),
    )


def password_reset(c):
    return _simple(
        "Reset your SkillBridge password",
        "Password reset requested",
        [
            "Someone (hopefully you) requested a password reset. The link expires in 60 minutes and can be used once.",
            "If you did not request this, you can ignore this email; your password will not change.",
        ],
        ("Reset password", c["link"]),
    )


def password_changed(c):
    return _simple("Your password was changed", "Password changed", [
        "Your SkillBridge password was just changed and other sessions were signed out.",
        "If this was not you, reset your password immediately and contact support.",
    ])


def org_submitted_admin(c):
    return _simple(
        f"Verification request: {c['org']}",
        "New organization verification request",
        [f"{c['org']} submitted documents for review."],
        ("Review request", url(f"/admin/verification/{c['org_id']}")),
    )


def org_approved(c):
    return _simple(
        f"{c['org']} is now verified on SkillBridge",
        "Organization verified",
        [
            f"An administrator reviewed and approved {c['org']}. You can now publish opportunities publicly.",
            "The verified badge reflects a review of submitted documents by SkillBridge administrators.",
        ],
        ("Publish an opportunity", url("/provider/opportunities/new")),
    )


def org_rejected(c):
    return _simple(
        f"Verification update for {c['org']}",
        "Organization verification was not approved",
        [f"Reason: {c['reason']}", "You may correct your information and documents and resubmit."],
        ("Update and resubmit", url("/provider/verification")),
    )


def org_corrections(c):
    return _simple(
        f"Corrections requested for {c['org']}",
        "Please update your verification submission",
        [f"Requested changes: {c['reason']}"],
        ("Update submission", url("/provider/verification")),
    )


def org_suspended(c):
    return _simple(f"{c['org']} has been suspended", "Organization suspended", [f"Reason: {c['reason']}"])


def org_invite(c):
    return _simple(
        f"You are invited to join {c['org']} on SkillBridge",
        f"Join {c['org']}",
        [f"{c['inviter']} invited you as {c['role']}. The invitation expires in 7 days."],
        ("Accept invitation", c["link"]),
    )


def opportunity_published(c):
    return _simple(
        f"Published: {c['title']}",
        "Your opportunity is live",
        [f"\"{c['title']}\" is now publicly visible. Matching candidates are being identified in the background."],
        ("View listing", url(f"/opportunities/{c['opp_id']}")),
    )


def new_match(c):
    lines = [
        f"\"{c['title']}\" at {c['org']} matches your profile with an advisory compatibility score of {c['score']}%.",
        f"Matched skills: {c['matched'] or 'none'}",
        f"Skills to develop: {c['missing'] or 'none'}",
        "The score is a guide based on your profile; it is not a guarantee of selection.",
    ]
    return _simple(
        f"New match ({c['score']}%): {c['title']}",
        "A new opportunity matches your skills",
        lines,
        ("See why it matches", url(f"/student/recommendations/{c['opp_id']}")),
    )


def digest(c):
    lines = [f"- {m['title']} ({m['org']}) – {m['score']}%" for m in c["matches"]]
    return _simple(
        f"Your SkillBridge {c['period']} digest: {len(c['matches'])} new matches",
        f"{len(c['matches'])} new matching opportunities",
        lines + ["Scores are advisory and based on your profile."],
        ("View recommendations", url("/student/recommendations")),
    )


def application_submitted(c):
    return _simple(
        f"Application submitted: {c['title']}",
        "Your application was submitted",
        [f"We sent your application for \"{c['title']}\" at {c['org']}. You can track its status in your dashboard."],
        ("My applications", url("/student/applications")),
    )


def provider_new_application(c):
    return _simple(
        f"New application: {c['title']}",
        "New application received",
        [f"{c['student']} applied to \"{c['title']}\"."],
        ("Review application", url(f"/provider/applications/{c['app_id']}")),
    )


def application_status(c):
    msgs = {
        "viewed": "Your application has been viewed by the organization.",
        "under_review": "Your application is under review.",
        "shortlisted": "Good news: you have been shortlisted.",
        "assessment": "You have been moved to the assessment stage.",
        "accepted": "Congratulations! Your application was accepted.",
        "rejected": "The organization decided not to move forward with your application this time.",
    }
    return _simple(
        f"Application update: {c['title']}",
        f"Application status: {c['status_label']}",
        [msgs.get(c["status"], f"Status changed to {c['status_label']}."), f"Opportunity: {c['title']} at {c['org']}"],
        ("View application", url("/student/applications")),
    )


def interview_scheduled(c):
    lines = [
        f"{c['org']} scheduled an interview for \"{c['title']}\".",
        f"When: {c['when']} ({c['timezone']})",
        f"Type: {c['type']}",
    ]
    if c.get("link"):
        lines.append(f"Meeting link: {c['link']}")
    if c.get("location"):
        lines.append(f"Location: {c['location']}")
    if c.get("instructions"):
        lines.append(f"Instructions: {c['instructions']}")
    return _simple(f"Interview scheduled: {c['title']}", "Interview scheduled", lines, ("View interviews", url("/student/interviews")))


def interview_response(c):
    return _simple(
        f"Interview response from {c['student']}",
        "Candidate responded to interview",
        [f"{c['student']} responded: {c['response']}", c.get("note") or ""],
        ("Open interviews", url("/provider/interviews")),
    )


def deadline_approaching(c):
    return _simple(
        f"Deadline approaching: {c['title']}",
        "Application deadline approaching",
        [f"Applications for \"{c['title']}\" at {c['org']} close on {c['deadline']}."],
        ("View opportunity", url(f"/opportunities/{c['opp_id']}")),
    )


def project_recommendation(c):
    return _simple(
        "Project ideas picked for your skills",
        "New project ideas for you",
        [f"- {t}" for t in c["titles"]],
        ("Explore project ideas", url("/student/project-ideas")),
    )


def new_message(c):
    return _simple(
        f"New message from {c['sender']}",
        "You have a new message",
        [f"{c['sender']} sent you a message on SkillBridge."],
        ("Open messages", url(c["path"])),
    )


def project_application(c):
    return _simple(
        f"Project update: {c['title']}", c["heading"], [c["body"]], ("Open project", url(f"/projects/{c['project_id']}"))
    )


TEMPLATES: dict[str, Tmpl] = {
    "verify_email": verify_email,
    "registration_otp": registration_otp,
    "new_matches": new_matches,
    "welcome_student": welcome_student,
    "welcome_provider": welcome_provider,
    "password_reset": password_reset,
    "password_changed": password_changed,
    "org_submitted_admin": org_submitted_admin,
    "org_approved": org_approved,
    "org_rejected": org_rejected,
    "org_corrections": org_corrections,
    "org_suspended": org_suspended,
    "org_invite": org_invite,
    "opportunity_published": opportunity_published,
    "new_match": new_match,
    "digest": digest,
    "application_submitted": application_submitted,
    "provider_new_application": provider_new_application,
    "application_status": application_status,
    "interview_scheduled": interview_scheduled,
    "interview_response": interview_response,
    "deadline_approaching": deadline_approaching,
    "project_recommendation": project_recommendation,
    "new_message": new_message,
    "project_application": project_application,
}
