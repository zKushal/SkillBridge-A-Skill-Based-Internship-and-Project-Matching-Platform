"""Import every model so SQLAlchemy metadata and Alembic see all tables."""
from app.models.base import Base  # noqa: F401
from app.models.auth import (  # noqa: F401
    EmailOtp,
    EmailVerificationToken,
    LoginHistory,
    PasswordResetToken,
    Permission,
    Role,
    RolePermission,
    StoredFile,
    User,
    UserRole,
    UserSession,
)
from app.models.skills import RelatedSkill, Skill, SkillAlias, SkillCategory, SkillSuggestionReview  # noqa: F401
from app.models.organization import (  # noqa: F401
    Organization,
    OrganizationDocument,
    OrganizationInvite,
    OrganizationMember,
    OrganizationVerification,
    OrganizationVerificationHistory,
)
from app.models.project import (  # noqa: F401
    ProjectApplication,
    ProjectCategory,
    ProjectIdea,
    ProjectMember,
    ProjectOpportunity,
    SavedProject,
    SavedProjectIdea,
)
from app.models.student import (  # noqa: F401
    ProfileVisibilitySetting,
    Resume,
    StudentCertification,
    StudentEducation,
    StudentExperience,
    StudentPreference,
    StudentProfile,
    StudentProject,
    UserSkill,
)
from app.models.opportunity import (  # noqa: F401
    Opportunity,
    OpportunityAttachment,
    OpportunityCategory,
    OpportunityQuestion,
    OpportunityQuestionOption,
    OpportunitySkill,
    OpportunityView,
    SavedOpportunity,
    SavedSearch,
    SearchHistory,
)
from app.models.communication import (  # noqa: F401
    Conversation,
    ConversationParticipant,
    EmailLog,
    Message,
    Notification,
    NotificationPreference,
)
from app.models.matching import (  # noqa: F401
    MatchingAlgorithmVersion,
    MatchingConfiguration,
    MatchingResult,
    MatchingSkillDetail,
    MatchNotificationHistory,
    ModelStatus,
    OpportunityEmbedding,
    StudentEmbedding,
)
from app.models.application import (  # noqa: F401
    Application,
    ApplicationAnswer,
    ApplicationDocument,
    ApplicationStatusHistory,
    Interview,
    RecruiterNote,
)
from app.models.admin import AdminReview, AuditLog, ContentModeration, PlatformSetting, Report  # noqa: F401
