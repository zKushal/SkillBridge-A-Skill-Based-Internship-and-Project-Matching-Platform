"""Organization member permission matrix."""
from app.models.enums import OrgMemberRole

ORG_PERMISSIONS: dict[OrgMemberRole, set[str]] = {
    OrgMemberRole.OWNER: {
        "view", "edit_profile", "manage_members", "manage_documents", "submit_verification",
        "manage_opportunities", "publish_opportunities", "manage_applications", "manage_interviews",
        "message_candidates", "view_analytics", "manage_projects", "export_applications",
    },
    OrgMemberRole.HR_MANAGER: {
        "view", "edit_profile", "manage_documents", "submit_verification", "manage_opportunities",
        "publish_opportunities", "manage_applications", "manage_interviews", "message_candidates",
        "view_analytics", "manage_projects", "export_applications",
    },
    OrgMemberRole.RECRUITER: {
        "view", "manage_opportunities", "manage_applications", "manage_interviews", "message_candidates",
        "view_analytics", "manage_projects",
    },
    OrgMemberRole.READ_ONLY: {"view", "view_analytics"},
}


def org_can(role: OrgMemberRole, action: str) -> bool:
    return action in ORG_PERMISSIONS.get(role, set())
