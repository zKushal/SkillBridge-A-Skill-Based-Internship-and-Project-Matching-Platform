from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    applications,
    auth,
    conversations,
    interviews,
    matching,
    misc,
    notifications,
    opportunities,
    organizations,
    projects,
    resumes,
    skills,
    students,
    uploads,
)

api_router = APIRouter(prefix="/api/v1")
for m in (auth, students, resumes, skills, organizations, opportunities, applications, interviews, matching,
          notifications, conversations, projects, uploads, admin, misc):
    api_router.include_router(m.router)
