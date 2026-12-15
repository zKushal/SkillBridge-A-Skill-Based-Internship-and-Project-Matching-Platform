"""Default platform roles and permissions (seeded into roles / permissions / role_permissions)."""
PERMISSIONS = {
    "student.profile.manage": "Manage own student profile",
    "student.apply": "Apply to opportunities",
    "provider.organization.manage": "Manage organizations the user belongs to",
    "provider.opportunity.manage": "Manage opportunities of own organizations",
    "admin.dashboard.view": "View admin dashboard",
    "admin.users.manage": "Activate, deactivate and suspend users",
    "admin.organizations.review": "Review organization verification",
    "admin.opportunities.moderate": "Moderate opportunities",
    "admin.skills.manage": "Manage skill taxonomy",
    "admin.reports.manage": "Handle reports",
    "admin.settings.manage": "Configure platform and matching settings",
    "admin.audit.view": "View audit and email logs",
    "admin.project_ideas.manage": "Manage project ideas directory",
}

ROLE_PERMISSIONS = {
    "student": ["student.profile.manage", "student.apply"],
    "provider": ["provider.organization.manage", "provider.opportunity.manage"],
    "admin": [p for p in PERMISSIONS if p.startswith("admin.")],
}

ROLE_DESCRIPTIONS = {
    "student": "Student / job seeker",
    "provider": "Organization member / opportunity provider",
    "admin": "Platform administrator",
}
