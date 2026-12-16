# SkillBridge API reference

Generated from the OpenAPI schema by `scripts/gen_api_docs.py`. The interactive version with request and response
schemas is at **http://localhost:8000/docs** while the stack is running.

## Conventions

- Base path: `/api/v1`. The web app calls the API through its own origin (`/api/...` is proxied), so cookies stay first-party.
- Authentication: HttpOnly session cookie `sb_session`. Every POST/PUT/PATCH/DELETE must send the value of the readable
  `sb_csrf` cookie in the `X-CSRF-Token` header (double-submit CSRF protection).
- Roles are always taken from the server-side session, never from the request body. Organization routes check that the
  caller is an active member with the required organization role (Owner, HR Manager, Recruiter, Read-only).
- Errors: `{"error": {"code": "...", "message": "...", "details": ...}}`. Validation errors (422) list
  `[{"field": ..., "message": ...}]` in `details`.
- Lists are paginated with `page` and `page_size` and return `{items, total, page, page_size}`.
- Rate limits: login 10 attempts / 15 min, sensitive actions (registration, password reset, resend) 20 / hour.

219 operations in 15 groups.

## admin

| Method | Path | Summary |
|---|---|---|
| POST | `/api/v1/admin/ai/retry` | Ai Retry |
| GET | `/api/v1/admin/ai/status` | Ai Status |
| GET | `/api/v1/admin/analytics` | Analytics |
| GET | `/api/v1/admin/applications` | Applications |
| GET | `/api/v1/admin/audit-logs` | Audit Logs |
| GET | `/api/v1/admin/email-logs` | Email Logs |
| POST | `/api/v1/admin/email-logs/{log_id}/retry` | Retry Email |
| GET | `/api/v1/admin/matching/config` | Get Matching Config |
| PUT | `/api/v1/admin/matching/config` | Set Matching Config |
| POST | `/api/v1/admin/matching/recompute` | Recompute |
| GET | `/api/v1/admin/matching/stats` | Matching Stats |
| GET | `/api/v1/admin/moderation` | Moderation History |
| GET | `/api/v1/admin/opportunities` | Opportunities |
| POST | `/api/v1/admin/opportunities/{opp_id}/moderate` | Moderate |
| GET | `/api/v1/admin/organizations` | Organizations |
| GET | `/api/v1/admin/organizations/{org_id}` | Organization Detail |
| POST | `/api/v1/admin/organizations/{org_id}/decision` | Org Decision |
| POST | `/api/v1/admin/organizations/{org_id}/documents/{doc_id}` | Review Document |
| GET | `/api/v1/admin/project-ideas` | List Ideas |
| POST | `/api/v1/admin/project-ideas` | Create Idea |
| DELETE | `/api/v1/admin/project-ideas/{idea_id}` | Delete Idea |
| PUT | `/api/v1/admin/project-ideas/{idea_id}` | Update Idea |
| GET | `/api/v1/admin/reports` | Reports |
| POST | `/api/v1/admin/reports/{report_id}` | Resolve Report |
| GET | `/api/v1/admin/settings` | Get Settings |
| PUT | `/api/v1/admin/settings` | Set Setting |
| GET | `/api/v1/admin/skill-categories` | List Categories |
| POST | `/api/v1/admin/skill-categories` | Create Category |
| PUT | `/api/v1/admin/skill-categories/{cat_id}` | Update Category |
| GET | `/api/v1/admin/skill-suggestions` | Skill Suggestions |
| POST | `/api/v1/admin/skill-suggestions/{sug_id}` | Decide Suggestion |
| GET | `/api/v1/admin/skills` | List Skills |
| POST | `/api/v1/admin/skills` | Create Skill |
| POST | `/api/v1/admin/skills/merge` | Merge Skills |
| PUT | `/api/v1/admin/skills/{skill_id}` | Update Skill |
| POST | `/api/v1/admin/skills/{skill_id}/aliases` | Add Alias |
| DELETE | `/api/v1/admin/skills/{skill_id}/aliases/{alias_id}` | Remove Alias |
| POST | `/api/v1/admin/skills/{skill_id}/relations` | Add Relation |
| DELETE | `/api/v1/admin/skills/{skill_id}/relations/{relation_id}` | Remove Relation |
| GET | `/api/v1/admin/stats` | Stats |
| GET | `/api/v1/admin/users` | Users |
| GET | `/api/v1/admin/users/{user_id}` | User Detail |
| POST | `/api/v1/admin/users/{user_id}/status` | User Action |
| GET | `/api/v1/admin/verification-requests` | Verification Queue |

## applications

| Method | Path | Summary |
|---|---|---|
| POST | `/api/v1/application-status/{org_id}/{app_id}` | Change Status |
| GET | `/api/v1/applications/mine` | My Applications |
| GET | `/api/v1/applications/mine/{app_id}` | My Application |
| POST | `/api/v1/applications/mine/{app_id}/withdraw` | Withdraw |
| POST | `/api/v1/applications/opportunities/{opp_id}` | Apply |
| GET | `/api/v1/organizations/{org_id}/applications` | Org Applications |
| GET | `/api/v1/organizations/{org_id}/applications/export` | Export Applications |
| GET | `/api/v1/organizations/{org_id}/applications/{app_id}` | Org Application |
| POST | `/api/v1/organizations/{org_id}/applications/{app_id}/notes` | Add Note |
| DELETE | `/api/v1/organizations/{org_id}/applications/{app_id}/notes/{note_id}` | Delete Note |

## auth

| Method | Path | Summary |
|---|---|---|
| POST | `/api/v1/auth/change-password` | Change Password |
| GET | `/api/v1/auth/csrf` | Refresh Csrf |
| POST | `/api/v1/auth/deactivate` | Deactivate Self |
| POST | `/api/v1/auth/forgot-password` | Forgot Password |
| POST | `/api/v1/auth/login` | Login |
| GET | `/api/v1/auth/login-history` | Login History |
| POST | `/api/v1/auth/logout` | Logout |
| GET | `/api/v1/auth/me` | Me |
| PATCH | `/api/v1/auth/me` | Update Me |
| POST | `/api/v1/auth/register/provider` | Register Provider |
| POST | `/api/v1/auth/register/student/send-otp` | Email a 6-digit registration code (`{email}`) |
| POST | `/api/v1/auth/register/student` | Register Student (requires `otp` from the email) |
| POST | `/api/v1/auth/resend-verification` | Resend Verification |
| POST | `/api/v1/auth/reset-password` | Reset Password |
| GET | `/api/v1/auth/sessions` | List Sessions |
| DELETE | `/api/v1/auth/sessions/{session_id}` | Revoke Session |
| POST | `/api/v1/auth/verify-email` | Verify Email |

## interviews

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/interviews/mine` | My Interviews |
| POST | `/api/v1/interviews/mine/{interview_id}/respond` | Respond |
| GET | `/api/v1/interviews/organizations/{org_id}` | Org Interviews |
| POST | `/api/v1/interviews/organizations/{org_id}` | Schedule |
| PATCH | `/api/v1/interviews/organizations/{org_id}/{interview_id}` | Update Interview |

## matching

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/matching/opportunities/{opp_id}` | Explanation |
| GET | `/api/v1/matching/status` | Model Status |
| GET | `/api/v1/organizations/{org_id}/candidates` | Search Candidates |
| GET | `/api/v1/organizations/{org_id}/candidates/{student_id}` | Candidate Profile |
| GET | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/matching-candidates` | Matching Candidates |
| GET | `/api/v1/project-ideas` | List Ideas |
| POST | `/api/v1/project-ideas/generate` | Generate |
| GET | `/api/v1/project-ideas/saved` | Saved Ideas |
| GET | `/api/v1/project-ideas/{idea_id}` | Get Idea |
| DELETE | `/api/v1/project-ideas/{idea_id}/save` | Unsave Idea |
| PATCH | `/api/v1/project-ideas/{idea_id}/save` | Update Saved Idea |
| POST | `/api/v1/project-ideas/{idea_id}/save` | Save Idea |
| GET | `/api/v1/recommendations` | Recommendations |
| POST | `/api/v1/recommendations/refresh` | Refresh |
| POST | `/api/v1/skill-gap` | Skill Gap |
| GET | `/api/v1/skill-gap/career-paths` | Career Paths |
| POST | `/api/v1/skill-gap/roadmap` | Learning Roadmap |
| GET | `/api/v1/student-profiles/me/assistant` | Profile Assistant |

## messaging

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/conversations` | List Conversations |
| POST | `/api/v1/conversations` | Start |
| POST | `/api/v1/conversations/{conv_id}/block` | Block |
| GET | `/api/v1/conversations/{conv_id}/messages` | Messages |
| POST | `/api/v1/conversations/{conv_id}/report` | Report |
| POST | `/api/v1/messages/{conv_id}` | Send |

## notifications

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/notifications` | List Notifications |
| GET | `/api/v1/notifications/preferences` | Get Preferences |
| PUT | `/api/v1/notifications/preferences` | Set Preferences |
| POST | `/api/v1/notifications/read-all` | Mark All |
| GET | `/api/v1/notifications/unread-count` | Unread Count |
| POST | `/api/v1/notifications/{notification_id}/read` | Mark Read |

## opportunities

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/opportunities/featured` | Featured |
| GET | `/api/v1/opportunities/saved` | Saved Opportunities |
| GET | `/api/v1/opportunities/{opp_id}` | Public Detail |
| DELETE | `/api/v1/opportunities/{opp_id}/save` | Unsave Opportunity |
| POST | `/api/v1/opportunities/{opp_id}/save` | Save Opportunity |
| GET | `/api/v1/opportunities/{opp_id}/similar` | Similar |
| GET | `/api/v1/opportunity-categories` | Categories |
| GET | `/api/v1/opportunity-search` | Search |
| DELETE | `/api/v1/opportunity-search/history` | Clear History |
| GET | `/api/v1/opportunity-search/history` | History |
| GET | `/api/v1/opportunity-search/saved-searches` | Saved Searches |
| POST | `/api/v1/opportunity-search/saved-searches` | Save Search |
| DELETE | `/api/v1/opportunity-search/saved-searches/{search_id}` | Delete Saved Search |
| GET | `/api/v1/opportunity-search/suggestions` | Suggestions |
| GET | `/api/v1/organizations/{org_id}/opportunities` | List Org Opportunities |
| POST | `/api/v1/organizations/{org_id}/opportunities` | Create Opportunity |
| DELETE | `/api/v1/organizations/{org_id}/opportunities/{opp_id}` | Delete Draft |
| GET | `/api/v1/organizations/{org_id}/opportunities/{opp_id}` | Get Org Opportunity |
| PUT | `/api/v1/organizations/{org_id}/opportunities/{opp_id}` | Update Opportunity |
| POST | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/attachments` | Add Attachment |
| DELETE | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/attachments/{att_id}` | Remove Attachment |
| POST | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/banner` | Upload Banner |
| POST | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/close` | Close |
| POST | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/duplicate` | Duplicate |
| DELETE | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/images/{file_id}` | Remove Image |
| POST | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/pause` | Pause |
| POST | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/publish` | Publish |
| POST | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/reopen` | Reopen |
| GET | `/api/v1/organizations/{org_id}/opportunities/{opp_id}/statistics` | Opp Stats |
| POST | `/api/v1/organizations/{org_id}/opportunity-tools/assistant` | Ai Assistant |
| POST | `/api/v1/organizations/{org_id}/opportunity-tools/extract-skills` | Ai Extract |

## organizations

| Method | Path | Summary |
|---|---|---|
| POST | `/api/v1/organization-invites/accept` | Accept Invite |
| GET | `/api/v1/organization-invites/lookup` | Lookup Invite |
| POST | `/api/v1/organization-invites/register` | Register From Invite |
| GET | `/api/v1/organization-members/{org_id}` | List Members |
| GET | `/api/v1/organization-members/{org_id}/invites` | List Invites |
| POST | `/api/v1/organization-members/{org_id}/invites` | Invite |
| DELETE | `/api/v1/organization-members/{org_id}/invites/{invite_id}` | Revoke Invite |
| DELETE | `/api/v1/organization-members/{org_id}/{member_id}` | Remove Member |
| PATCH | `/api/v1/organization-members/{org_id}/{member_id}` | Change Role |
| GET | `/api/v1/organization-verification/{org_id}` | Verification Status |
| POST | `/api/v1/organization-verification/{org_id}/submit` | Submit |
| GET | `/api/v1/organizations/mine` | My Orgs |
| GET | `/api/v1/organizations/public` | Verified Orgs |
| GET | `/api/v1/organizations/public/{slug_or_id}` | Public Org |
| GET | `/api/v1/organizations/{org_id}` | Get Org |
| PATCH | `/api/v1/organizations/{org_id}` | Update Org |
| GET | `/api/v1/organizations/{org_id}/documents` | List Docs |
| POST | `/api/v1/organizations/{org_id}/documents` | Upload Doc |
| DELETE | `/api/v1/organizations/{org_id}/documents/{doc_id}` | Delete Doc |
| POST | `/api/v1/organizations/{org_id}/logo` | Upload Logo |

## projects

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/project-opportunities` | Browse |
| POST | `/api/v1/project-opportunities` | Create |
| GET | `/api/v1/project-opportunities/categories` | Categories |
| GET | `/api/v1/project-opportunities/organization/{org_id}` | Org Projects |
| GET | `/api/v1/project-opportunities/saved` | Saved |
| GET | `/api/v1/project-opportunities/{project_id}` | Detail |
| PUT | `/api/v1/project-opportunities/{project_id}` | Update |
| GET | `/api/v1/project-opportunities/{project_id}/applications` | Applications |
| POST | `/api/v1/project-opportunities/{project_id}/applications/{app_id}` | Decide |
| POST | `/api/v1/project-opportunities/{project_id}/apply` | Join |
| POST | `/api/v1/project-opportunities/{project_id}/files` | Upload File |
| DELETE | `/api/v1/project-opportunities/{project_id}/members/{user_id}` | Remove Member |
| DELETE | `/api/v1/project-opportunities/{project_id}/save` | Unsave |
| POST | `/api/v1/project-opportunities/{project_id}/save` | Save |
| POST | `/api/v1/project-opportunities/{project_id}/status` | Set Status |

## resumes

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/resumes` | List Resumes |
| POST | `/api/v1/resumes` | Upload Resume |
| DELETE | `/api/v1/resumes/{resume_id}` | Delete Resume |
| POST | `/api/v1/resumes/{resume_id}/approve-skills` | Approve Extracted Skills |
| POST | `/api/v1/resumes/{resume_id}/default` | Make Default |
| POST | `/api/v1/resumes/{resume_id}/parse` | Reparse |

## skills

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/skills` | Search Skills |
| GET | `/api/v1/skills/categories` | Categories |
| POST | `/api/v1/skills/resolve` | Resolve |

## student-profiles

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/certifications` | List Certs |
| POST | `/api/v1/certifications` | Add Cert |
| DELETE | `/api/v1/certifications/{item_id}` | Delete Cert |
| PUT | `/api/v1/certifications/{item_id}` | Update Cert |
| POST | `/api/v1/certifications/{item_id}/file` | Upload Cert File |
| GET | `/api/v1/education` | List Education |
| POST | `/api/v1/education` | Add Education |
| DELETE | `/api/v1/education/{item_id}` | Delete Education |
| PUT | `/api/v1/education/{item_id}` | Update Education |
| POST | `/api/v1/education/{item_id}/certificate` | Upload Education Certificate |
| GET | `/api/v1/experience` | List Experience |
| POST | `/api/v1/experience` | Add Experience |
| DELETE | `/api/v1/experience/{item_id}` | Delete Experience |
| PUT | `/api/v1/experience/{item_id}` | Update Experience |
| GET | `/api/v1/skills/me` | My Skills |
| POST | `/api/v1/skills/me` | Add Skill |
| DELETE | `/api/v1/skills/me/{item_id}` | Delete Skill |
| PATCH | `/api/v1/skills/me/{item_id}` | Update Skill |
| GET | `/api/v1/student-profiles/me` | Get Profile |
| PUT | `/api/v1/student-profiles/me` | Update Profile |
| GET | `/api/v1/student-profiles/me/completion` | Completion |
| POST | `/api/v1/student-profiles/me/photo` | Upload Photo |
| GET | `/api/v1/student-profiles/me/preferences` | Get Prefs |
| PUT | `/api/v1/student-profiles/me/preferences` | Set Prefs |
| GET | `/api/v1/student-profiles/me/visibility` | Get Visibility |
| PUT | `/api/v1/student-profiles/me/visibility` | Set Visibility |
| GET | `/api/v1/student-projects` | List Projects |
| POST | `/api/v1/student-projects` | Add Project |
| DELETE | `/api/v1/student-projects/{item_id}` | Delete Project |
| PUT | `/api/v1/student-projects/{item_id}` | Update Project |
| POST | `/api/v1/student-projects/{item_id}/images` | Add Project Image |
| DELETE | `/api/v1/student-projects/{item_id}/images/{file_id}` | Remove Project Image |

## system

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/analytics/organizations/{org_id}` | Provider Analytics |
| GET | `/api/v1/analytics/student` | Student Analytics |
| GET | `/api/v1/health` | Health |
| POST | `/api/v1/reports` | Create Report |
| GET | `/api/v1/settings/public` | Public Settings |
| GET | `/api/v1/stats/public` | Public Stats |

## uploads

| Method | Path | Summary |
|---|---|---|
| GET | `/api/v1/uploads/{file_id}` | Download |
