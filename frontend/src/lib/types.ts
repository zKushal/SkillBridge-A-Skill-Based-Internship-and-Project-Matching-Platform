export type OrgSummary = { id: string; name: string; slug: string; is_verified: boolean; verification_status: string; logo_url: string | null; city: string | null; country: string | null; org_type: string };
export type OppSkill = { skill_id: string; name: string; kind: "required" | "preferred"; importance: number; min_proficiency: string | null; is_mandatory: boolean; description: string | null };
export type Opportunity = {
  id: string; title: string; opportunity_type: string; category: { id: string; name: string } | null; short_description: string | null;
  organization: OrgSummary; compensation: string; compensation_min: number | null; compensation_max: number | null; currency: string | null;
  pay_frequency: string | null; duration: string | null; duration_months: number | null; work_arrangement: string; location: string | null;
  city: string | null; country: string | null; experience_level: string; min_education: string | null; application_deadline: string | null;
  published_at: string | null; status: string; vacancies: number | null; banner_url: string | null; skills: OppSkill[]; accepting_applications: boolean;
  saved?: boolean; match?: { score: number; is_eligible: boolean; matched: string[]; missing: string[]; partial?: string[] };
};
export type Question = { id: string; question: string; question_type: string; is_required: boolean; options: string[] };
export type OpportunityFull = Opportunity & {
  description: string; responsibilities: string | null; requirements: string | null; preferred_education: string | null;
  education_mandatory: boolean; required_degree_field: string | null; mandatory_certifications: string[]; work_authorization_country: string | null;
  onsite_availability_required: boolean; working_hours: string | null; start_date: string | null; application_instructions: string | null;
  contact_person: string | null; image_urls: string[]; image_file_ids: string[]; questions: Question[]; view_count: number | null; category_id: string | null;
  contact_email?: string | null; moderation_note?: string | null; requirements_version?: number; created_at?: string; updated_at?: string; banner_file_id?: string | null;
  attachments?: { id: string; title: string; file_name: string; url: string; size_bytes: number }[];
  my_application?: { id: string; status: string; submitted_at: string } | null; preview?: boolean; apply_blocked_reason?: string | null;
};
export type MatchDetail = { skill: string; kind: string; match_type: string; student_skill: string | null; credit: number; similarity: number | null; proficiency_met: boolean | null; evidence: string; note: string };
export type MatchExplanation = {
  total_score: number; required_score: number | null; preferred_score: number | null; proficiency_score: number | null; education_score: number | null; preference_score: number | null;
  applied_weights: Record<string, number>; matched_skills: { skill: string; kind: string; type: string; student_skill: string; proficiency_met: boolean | null; evidence: string }[];
  partial_matches: { skill: string; kind: string; type: string; student_skill: string; similarity: number | null; credit: number; note: string }[];
  missing_skills: { skill: string; kind: string; importance: number; mandatory: boolean }[]; additional_skills: string[]; is_eligible: boolean;
  eligibility_issues: { requirement: string; status: string; message: string }[]; explanation: string[]; algorithm_version: string; semantic_used: boolean; calculated_at: string;
  details?: MatchDetail[]; reproducible?: boolean; notice?: string;
};
export const OPPORTUNITY_TYPES = ["internship", "full_time", "part_time", "remote_job", "freelance", "apprenticeship", "training", "volunteer", "research_project", "software_project", "open_source", "hackathon", "competition", "collaborative_project"];
export const WORK_ARRANGEMENTS = ["onsite", "remote", "hybrid"];
export const EXPERIENCE_LEVELS = ["none", "entry", "junior", "mid", "senior"];
export const EDUCATION_LEVELS = ["none", "secondary", "higher_secondary", "diploma", "bachelor", "master", "doctorate"];
export const PROFICIENCIES = ["beginner", "intermediate", "advanced", "expert"];
export const COMPENSATIONS = ["paid", "unpaid", "negotiable", "performance_based"];
export const PAY_FREQUENCIES = ["hourly", "daily", "weekly", "monthly", "yearly", "one_time"];
export const ORG_TYPES = ["company", "startup", "it_organization", "ngo", "government", "educational", "research", "other"];
export const ORG_ROLES = ["owner", "hr_manager", "recruiter", "read_only"];
export const APPLICATION_STATUSES = ["submitted", "viewed", "under_review", "shortlisted", "interview_scheduled", "assessment", "accepted", "rejected", "withdrawn", "archived"];
export const INTERVIEW_TYPES = ["online", "in_person", "phone"];
export const DIFFICULTIES = ["beginner", "intermediate", "advanced"];
export const PROJECT_KINDS = ["software", "research", "open_source", "student_team", "hackathon", "competition", "mentorship"];
export const VISIBILITIES = ["public", "verified_orgs", "private"];

export type OrgAnalytics = {
  opportunities: { total: number; published: number }; views: number; applications: number; conversion_rate: number | null;
  applications_by_status: Record<string, number>; shortlisted: number;
  listing_performance: { id: string; title: string; status: string; views: number; applications: number }[];
  timeseries: { date: string; applications: number; views: number }[]; applicant_skills: { skill: string; applicants: number }[];
  matching: { candidates: number; strong: number; average: number | null };
};
