from enum import StrEnum


class RoleName(StrEnum):
    STUDENT = "student"
    PROVIDER = "provider"
    ADMIN = "admin"


class AccountStatus(StrEnum):
    PENDING_VERIFICATION = "pending_verification"
    ACTIVE = "active"
    DEACTIVATED = "deactivated"
    SUSPENDED = "suspended"


class Proficiency(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


PROFICIENCY_RANK = {Proficiency.BEGINNER: 1, Proficiency.INTERMEDIATE: 2, Proficiency.ADVANCED: 3, Proficiency.EXPERT: 4}


class EducationLevel(StrEnum):
    NONE = "none"
    SECONDARY = "secondary"
    HIGHER_SECONDARY = "higher_secondary"
    DIPLOMA = "diploma"
    BACHELOR = "bachelor"
    MASTER = "master"
    DOCTORATE = "doctorate"


EDUCATION_RANK = {
    EducationLevel.NONE: 0,
    EducationLevel.SECONDARY: 1,
    EducationLevel.HIGHER_SECONDARY: 2,
    EducationLevel.DIPLOMA: 3,
    EducationLevel.BACHELOR: 4,
    EducationLevel.MASTER: 5,
    EducationLevel.DOCTORATE: 6,
}


class ExperienceLevel(StrEnum):
    NONE = "none"
    ENTRY = "entry"
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"


EXPERIENCE_MIN_YEARS = {
    ExperienceLevel.NONE: 0.0,
    ExperienceLevel.ENTRY: 0.0,
    ExperienceLevel.JUNIOR: 1.0,
    ExperienceLevel.MID: 3.0,
    ExperienceLevel.SENIOR: 5.0,
}


class Visibility(StrEnum):
    PUBLIC = "public"
    VERIFIED_ORGS = "verified_orgs"
    PRIVATE = "private"


class OrgVerificationStatus(StrEnum):
    INCOMPLETE = "incomplete"
    PENDING_EMAIL = "pending_email_verification"
    EMAIL_VERIFIED = "email_verified"
    UNDER_REVIEW = "under_review"
    CORRECTIONS_REQUESTED = "corrections_requested"
    VERIFIED = "verified"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class OrgType(StrEnum):
    COMPANY = "company"
    STARTUP = "startup"
    IT_ORGANIZATION = "it_organization"
    NGO = "ngo"
    GOVERNMENT = "government"
    EDUCATIONAL = "educational"
    RESEARCH = "research"
    OTHER = "other"


class OrgMemberRole(StrEnum):
    OWNER = "owner"
    HR_MANAGER = "hr_manager"
    RECRUITER = "recruiter"
    READ_ONLY = "read_only"


class OpportunityType(StrEnum):
    INTERNSHIP = "internship"
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    REMOTE_JOB = "remote_job"
    FREELANCE = "freelance"
    APPRENTICESHIP = "apprenticeship"
    TRAINING = "training"
    VOLUNTEER = "volunteer"
    RESEARCH_PROJECT = "research_project"
    SOFTWARE_PROJECT = "software_project"
    OPEN_SOURCE = "open_source"
    HACKATHON = "hackathon"
    COMPETITION = "competition"
    COLLABORATIVE_PROJECT = "collaborative_project"


OPPORTUNITY_GROUP = {
    "internship": {OpportunityType.INTERNSHIP, OpportunityType.APPRENTICESHIP, OpportunityType.TRAINING},
    "job": {OpportunityType.FULL_TIME, OpportunityType.PART_TIME, OpportunityType.REMOTE_JOB, OpportunityType.FREELANCE},
    "project": {
        OpportunityType.RESEARCH_PROJECT,
        OpportunityType.SOFTWARE_PROJECT,
        OpportunityType.OPEN_SOURCE,
        OpportunityType.HACKATHON,
        OpportunityType.COMPETITION,
        OpportunityType.COLLABORATIVE_PROJECT,
        OpportunityType.VOLUNTEER,
    },
}


class OpportunityStatus(StrEnum):
    DRAFT = "draft"
    PENDING_REVIEW = "pending_review"
    PUBLISHED = "published"
    PAUSED = "paused"
    CLOSED = "closed"
    EXPIRED = "expired"
    REJECTED = "rejected"


class Compensation(StrEnum):
    PAID = "paid"
    UNPAID = "unpaid"
    NEGOTIABLE = "negotiable"
    PERFORMANCE_BASED = "performance_based"


class PayFrequency(StrEnum):
    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"
    ONE_TIME = "one_time"


class WorkArrangement(StrEnum):
    ONSITE = "onsite"
    REMOTE = "remote"
    HYBRID = "hybrid"


class SkillRequirementKind(StrEnum):
    REQUIRED = "required"
    PREFERRED = "preferred"


class ApplicationStatus(StrEnum):
    SUBMITTED = "submitted"
    VIEWED = "viewed"
    UNDER_REVIEW = "under_review"
    SHORTLISTED = "shortlisted"
    INTERVIEW_SCHEDULED = "interview_scheduled"
    ASSESSMENT = "assessment"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"
    ARCHIVED = "archived"


ACTIVE_APPLICATION_STATUSES = {
    ApplicationStatus.SUBMITTED,
    ApplicationStatus.VIEWED,
    ApplicationStatus.UNDER_REVIEW,
    ApplicationStatus.SHORTLISTED,
    ApplicationStatus.INTERVIEW_SCHEDULED,
    ApplicationStatus.ASSESSMENT,
    ApplicationStatus.ACCEPTED,
}


class InterviewType(StrEnum):
    ONLINE = "online"
    IN_PERSON = "in_person"
    PHONE = "phone"


class InterviewStatus(StrEnum):
    SCHEDULED = "scheduled"
    CONFIRMED = "confirmed"
    RESCHEDULE_REQUESTED = "reschedule_requested"
    DECLINED = "declined"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Difficulty(StrEnum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class ProjectKind(StrEnum):
    SOFTWARE = "software"
    RESEARCH = "research"
    OPEN_SOURCE = "open_source"
    STUDENT_TEAM = "student_team"
    HACKATHON = "hackathon"
    COMPETITION = "competition"
    MENTORSHIP = "mentorship"


class ProjectStatus(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CLOSED = "closed"


class ProjectApplicationStatus(StrEnum):
    PENDING = "pending"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class EmailStatus(StrEnum):
    QUEUED = "queued"
    SENDING = "sending"
    SENT = "sent"
    RETRYING = "retrying"
    FAILED = "failed"
    SKIPPED = "skipped"


class ReportStatus(StrEnum):
    OPEN = "open"
    REVIEWING = "reviewing"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class FileKind(StrEnum):
    PROFILE_PHOTO = "profile_photo"
    ORG_LOGO = "org_logo"
    ORG_COVER = "org_cover"
    ORG_DOCUMENT = "org_document"
    OPPORTUNITY_IMAGE = "opportunity_image"
    OPPORTUNITY_ATTACHMENT = "opportunity_attachment"
    RESUME = "resume"
    CERTIFICATE = "certificate"
    PROJECT_IMAGE = "project_image"
    APPLICATION_DOCUMENT = "application_document"
    PROJECT_FILE = "project_file"
    EDUCATION_CERTIFICATE = "education_certificate"


PUBLIC_FILE_KINDS = {
    FileKind.PROFILE_PHOTO,
    FileKind.ORG_LOGO,
    FileKind.ORG_COVER,
    FileKind.OPPORTUNITY_IMAGE,
    FileKind.PROJECT_IMAGE,
}
