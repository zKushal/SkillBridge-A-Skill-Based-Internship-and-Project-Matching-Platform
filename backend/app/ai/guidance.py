"""Skill-gap analysis, learning roadmap, project-idea generation and writing assistants.

Everything here works locally with deterministic rules and the curated taxonomy. An optional LLM adapter
(app.ai.llm) can enrich text when configured; outputs are always returned as suggestions, never saved silently.
"""
from __future__ import annotations

import re
import uuid
from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Opportunity,
    OpportunitySkill,
    ProjectIdea,
    RelatedSkill,
    Skill,
    StudentProfile,
    StudentProject,
    UserSkill,
)
from app.models.enums import OpportunityStatus

GUIDANCE_NOTICE = (
    "Generated learning guidance based on the SkillBridge skills taxonomy and current listings. "
    "It is not verified course content; check official documentation and course providers."
)

CAREER_PATHS: dict[str, dict] = {
    "backend-developer": {"title": "Backend Developer", "required": ["Python", "SQL", "REST API Development", "Git", "Authentication and Authorization", "API Testing", "Database Design"], "preferred": ["FastAPI", "Docker", "PostgreSQL", "Linux", "Unit Testing"]},
    "frontend-developer": {"title": "Frontend Developer", "required": ["HTML", "CSS", "JavaScript", "React", "Git", "Responsive Web Design"], "preferred": ["TypeScript", "Next.js", "Tailwind CSS", "Web Accessibility", "Jest"]},
    "full-stack-developer": {"title": "Full Stack Developer", "required": ["HTML", "CSS", "JavaScript", "React", "Node.js", "SQL", "REST API Development", "Git"], "preferred": ["TypeScript", "Docker", "PostgreSQL", "Authentication and Authorization", "CI/CD"]},
    "data-analyst": {"title": "Data Analyst", "required": ["SQL", "Microsoft Excel", "Data Analysis", "Data Visualization", "Statistics"], "preferred": ["Python", "Pandas", "Power BI", "Tableau"]},
    "data-scientist": {"title": "Data Scientist", "required": ["Python", "Statistics", "Pandas", "Machine Learning", "SQL", "Data Visualization"], "preferred": ["scikit-learn", "Deep Learning", "Big Data", "Git"]},
    "ml-engineer": {"title": "Machine Learning Engineer", "required": ["Python", "Machine Learning", "Deep Learning", "PyTorch", "Git", "Docker"], "preferred": ["MLOps", "TensorFlow", "Cloud Computing", "REST API Development"]},
    "mobile-developer": {"title": "Mobile Developer", "required": ["Mobile App Development", "Git", "REST API Development"], "preferred": ["Flutter", "React Native", "Kotlin", "Swift", "Firebase"]},
    "devops-engineer": {"title": "DevOps Engineer", "required": ["Linux", "Git", "Docker", "CI/CD", "Cloud Computing", "Bash"], "preferred": ["Kubernetes", "Terraform", "Monitoring and Logging", "Amazon Web Services"]},
    "security-analyst": {"title": "Cybersecurity Analyst", "required": ["Computer Networking", "Linux", "Cybersecurity", "Network Security", "Web Application Security"], "preferred": ["Penetration Testing", "Security Operations", "Python", "Cryptography"]},
    "qa-engineer": {"title": "QA / Test Engineer", "required": ["Software Testing", "Test Automation", "API Testing", "Git"], "preferred": ["Selenium", "Playwright", "Pytest", "CI/CD"]},
    "ui-ux-designer": {"title": "UI/UX Designer", "required": ["UI Design", "UX Design", "Figma", "Wireframing and Prototyping"], "preferred": ["Web Accessibility", "HTML", "CSS", "Communication"]},
}

PRACTICE = {
    "programming-languages": ("Solve 10 small exercises focusing on {s} syntax and standard library.", "Write a command-line tool in {s} that processes a CSV file."),
    "frontend-development": ("Rebuild a landing page using {s}.", "Build a responsive multi-page site with {s} and deploy it."),
    "backend-development": ("Expose two endpoints using {s} with input validation.", "Build a small CRUD API with {s}, tests and documentation."),
    "databases": ("Design a 4-table schema and write 10 queries in {s}.", "Model a library or shop database in {s} with indexes and constraints."),
    "machine-learning": ("Train a baseline model on a public dataset using {s}.", "Compare two models with {s} and report metrics honestly."),
    "artificial-intelligence": ("Follow an official tutorial applying {s} to a small dataset.", "Build a small demo app that uses {s}."),
    "data-science": ("Clean and summarise a public dataset using {s}.", "Produce a short insight report with charts using {s}."),
    "devops": ("Use {s} on one of your existing projects.", "Automate the build of a sample app using {s}."),
    "software-testing": ("Write tests for an existing function using {s}.", "Add {s} to a project and reach meaningful coverage of critical paths."),
    "cybersecurity": ("Complete a beginner lab on {s} in a safe, legal environment.", "Document a threat model for one of your projects applying {s}."),
    "networking": ("Set up a small lab practising {s}.", "Document and diagram a home lab network using {s}."),
    "cloud-computing": ("Deploy a static site using {s} free tier.", "Deploy an API with a managed database on {s}."),
}
DEFAULT_PRACTICE = ("Study the fundamentals of {s} and take notes.", "Apply {s} in a small project and write about what you learned.")


def _names_to_skills(db: Session, names: list[str]) -> dict[str, Skill]:
    rows = db.scalars(select(Skill).where(Skill.name.in_(names))).all()
    return {s.name: s for s in rows}


def student_skill_map(db: Session, user_id: uuid.UUID) -> dict[uuid.UUID, UserSkill]:
    return {s.skill_id: s for s in db.scalars(select(UserSkill).where(UserSkill.user_id == user_id))}


def demand(db: Session, skill_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not skill_ids:
        return {}
    rows = db.execute(
        select(OpportunitySkill.skill_id, func.count()).join(Opportunity, Opportunity.id == OpportunitySkill.opportunity_id)
        .where(Opportunity.status == OpportunityStatus.PUBLISHED, OpportunitySkill.skill_id.in_(skill_ids))
        .group_by(OpportunitySkill.skill_id)
    ).all()
    return {a: b for a, b in rows}


def _related_have(db: Session, skill_id: uuid.UUID, have: set[uuid.UUID]) -> tuple[uuid.UUID, float] | None:
    rows = db.execute(select(RelatedSkill.skill_id, RelatedSkill.related_skill_id, RelatedSkill.strength).where(
        RelatedSkill.relation_type == "related",
        ((RelatedSkill.skill_id == skill_id) & RelatedSkill.related_skill_id.in_(have))
        | ((RelatedSkill.related_skill_id == skill_id) & RelatedSkill.skill_id.in_(have)))).all()
    best = None
    for a, b, st in rows:
        other = b if a == skill_id else a
        if best is None or st > best[1]:
            best = (other, st)
    return best


def skill_gap(db: Session, user_id: uuid.UUID, *, career_path: str | None = None,
              opportunity_ids: list[uuid.UUID] | None = None) -> dict:
    """Compare a student's skills with a career path or selected opportunities."""
    targets: dict[uuid.UUID, dict] = {}
    target_label = ""
    if career_path:
        cp = CAREER_PATHS.get(career_path)
        if not cp:
            raise ValueError("Unknown career path")
        target_label = cp["title"]
        found = _names_to_skills(db, cp["required"] + cp["preferred"])
        for n in cp["required"]:
            if n in found:
                targets[found[n].id] = {"skill": found[n], "weight": 3, "kind": "required"}
        for n in cp["preferred"]:
            if n in found and found[n].id not in targets:
                targets[found[n].id] = {"skill": found[n], "weight": 1, "kind": "preferred"}
    if opportunity_ids:
        opps = db.scalars(select(Opportunity).where(Opportunity.id.in_(opportunity_ids))).all()
        target_label = target_label or ", ".join(o.title for o in opps[:3])
        for o in opps:
            for r in o.skills:
                w = r.importance * (2 if r.kind.value == "required" else 1)
                t = targets.setdefault(r.skill_id, {"skill": r.skill, "weight": 0, "kind": r.kind.value})
                t["weight"] += w
                if r.kind.value == "required":
                    t["kind"] = "required"
    have = student_skill_map(db, user_id)
    have_ids = set(have)
    dem = demand(db, list(targets))
    acquired, partial, missing = [], [], []
    for sid, t in targets.items():
        s = t["skill"]
        if sid in have:
            acquired.append({"skill": s.name, "proficiency": have[sid].proficiency.value, "kind": t["kind"]})
            continue
        rel = _related_have(db, sid, have_ids)
        if rel:
            other = db.get(Skill, rel[0])
            partial.append({"skill": s.name, "via": other.name if other else None, "strength": rel[1], "kind": t["kind"],
                            "note": f"Your {other.name if other else 'related skill'} is related; build direct evidence of {s.name}."})
        else:
            missing.append({"skill": s.name, "skill_id": str(sid), "kind": t["kind"], "weight": t["weight"], "demand": dem.get(sid, 0)})
    missing.sort(key=lambda m: (-(m["weight"] * 2 + m["demand"]), m["skill"]))
    priorities = [
        {"skill": m["skill"], "priority": "high" if i < 3 else "medium" if i < 6 else "low",
         "reason": f"{'Required' if m['kind']=='required' else 'Preferred'} for the target; appears in {m['demand']} open listing(s)."}
        for i, m in enumerate(missing)
    ]
    gap_names = [m["skill"] for m in missing] + [p["skill"] for p in partial]
    projects = recommend_ideas_for_skills(db, gap_names, limit=4)
    coverage = round(100 * len(acquired) / len(targets), 1) if targets else 0.0
    return {
        "target": target_label,
        "coverage": coverage,
        "acquired": sorted(acquired, key=lambda x: x["skill"]),
        "partial": partial,
        "missing": missing,
        "priorities": priorities,
        "recommended_projects": projects,
        "notice": GUIDANCE_NOTICE,
    }


def recommend_ideas_for_skills(db: Session, skills: list[str], limit: int = 4) -> list[dict]:
    if not skills:
        return []
    wanted = {s.lower() for s in skills}
    ideas = db.scalars(select(ProjectIdea).where(ProjectIdea.is_published.is_(True), ProjectIdea.generated_for.is_(None))).all()
    scored = []
    for idea in ideas:
        learned = {s.lower() for s in idea.skills_learned + idea.technologies}
        overlap = wanted & learned
        if overlap:
            scored.append((len(overlap), idea, sorted(overlap)))
    scored.sort(key=lambda x: (-x[0], x[1].title))
    return [{"id": str(i.id), "title": i.title, "difficulty": i.difficulty.value, "covers": ov} for _, i, ov in scored[:limit]]


def roadmap(db: Session, user_id: uuid.UUID, gap: dict) -> dict:
    """Ordered learning plan: prerequisites first, then by priority."""
    have_names = {s.skill.name for s in student_skill_map(db, user_id).values()}
    targets = [m["skill"] for m in gap["missing"]] + [p["skill"] for p in gap["partial"]]
    skills = _names_to_skills(db, targets)
    prereq_rows = db.execute(select(RelatedSkill.skill_id, RelatedSkill.related_skill_id).where(
        RelatedSkill.relation_type == "prerequisite", RelatedSkill.skill_id.in_([s.id for s in skills.values()]))).all()
    names_by_id = {s.id: s.name for s in db.scalars(select(Skill).where(
        Skill.id.in_([r[1] for r in prereq_rows] + [s.id for s in skills.values()])))}
    prereqs: dict[str, list[str]] = {}
    for a, b in prereq_rows:
        prereqs.setdefault(names_by_id[a], []).append(names_by_id[b])
    ordered: list[str] = []
    visiting: set[str] = set()

    def visit(n: str) -> None:
        if n in ordered or n in visiting:
            return
        visiting.add(n)
        for p in prereqs.get(n, []):
            if p in targets:
                visit(p)
        visiting.discard(n)
        ordered.append(n)

    for t in targets:
        visit(t)
    steps = []
    for i, name in enumerate(ordered, 1):
        s = skills.get(name)
        cat = s.category.slug if s and s.category else ""
        practice, mini = PRACTICE.get(cat, DEFAULT_PRACTICE)
        pre = prereqs.get(name, [])
        steps.append({
            "order": i,
            "skill": name,
            "priority": next((p["priority"] for p in gap["priorities"] if p["skill"] == name), "medium"),
            "prerequisites": [{"skill": p, "status": "acquired" if p in have_names else "to learn"} for p in pre],
            "practice_tasks": [practice.format(s=name)],
            "mini_project": mini.format(s=name),
            "expected_outcome": f"You can show evidence of {name} through a small project or certificate that you add to your profile.",
        })
    return {"target": gap["target"], "steps": steps, "notice": GUIDANCE_NOTICE}


def generate_project_ideas(db: Session, user_id: uuid.UUID, *, skills: list[str], domain: str | None,
                           difficulty: str | None, career_objective: str | None, technologies: list[str],
                           learning_goals: list[str], limit_per_level: int = 3) -> dict:
    profile_skills = [s.skill.name for s in student_skill_map(db, user_id).values()]
    use_skills = {s.lower() for s in (skills or profile_skills)}
    techs = {t.lower() for t in technologies}
    goals = {g.lower() for g in learning_goals}
    ideas = db.scalars(select(ProjectIdea).where(ProjectIdea.is_published.is_(True), ProjectIdea.generated_for.is_(None))).all()
    levels: dict[str, list[dict]] = {"beginner": [], "intermediate": [], "advanced": []}
    for idea in ideas:
        req = {s.lower() for s in idea.required_skills}
        tech = {s.lower() for s in idea.technologies}
        learned = {s.lower() for s in idea.skills_learned}
        score = 0.0
        score += 3 * len(use_skills & (req | tech)) / max(1, len(req | tech))
        score += 1.5 * len(techs & tech)
        score += 2 * len(goals & (learned | tech))
        if domain and domain.lower() in (idea.domain.lower(), (idea.title + idea.description).lower()):
            score += 2
        elif domain and domain.lower() in {"software", "ai/software"} and idea.domain in ("web", "ai"):
            score += 1.5
        if career_objective and any(career_objective.lower() in c.lower() or c.lower() in career_objective.lower() for c in idea.career_objectives):
            score += 1.5
        if difficulty and idea.difficulty.value == difficulty:
            score += 1
        if score <= 0:
            continue
        uses = sorted(s for s in idea.required_skills + idea.technologies if s.lower() in use_skills)
        new = sorted({s for s in idea.skills_learned + idea.technologies if s.lower() not in use_skills})
        levels[idea.difficulty.value].append({
            "id": str(idea.id), "title": idea.title, "problem_statement": idea.problem_statement,
            "description": idea.description, "technologies": idea.technologies, "required_skills": idea.required_skills,
            "difficulty": idea.difficulty.value, "objectives": idea.objectives, "modules": idea.modules,
            "development_steps": idea.steps, "expected_outcome": idea.expected_outcome,
            "skills_learned": idea.skills_learned, "domain": idea.domain,
            "personalization": {"uses_your_skills": uses, "new_skills": new[:8], "relevance": round(score, 2)},
        })
    for k in levels:
        levels[k].sort(key=lambda x: (-x["personalization"]["relevance"], x["title"]))
        levels[k] = levels[k][:limit_per_level]
    return {"levels": levels, "notice": GUIDANCE_NOTICE, "source": "curated templates personalised to your profile"}


# ------------------------------------------------------------------ writing assistants (rule-based)
ACTION_VERBS = {"built", "developed", "designed", "implemented", "created", "led", "improved", "automated", "deployed",
                "analysed", "analyzed", "optimized", "optimised", "tested", "integrated", "migrated", "reduced", "increased"}


def profile_suggestions(db: Session, user_id: uuid.UUID) -> list[dict]:
    p = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
    skills = list(student_skill_map(db, user_id).values())
    projects = db.scalars(select(StudentProject).where(StudentProject.user_id == user_id)).all()
    out: list[dict] = []
    top = [s.skill.name for s in sorted(skills, key=lambda s: -["beginner", "intermediate", "advanced", "expert"].index(s.proficiency.value))[:3]]
    if not p or not p.headline:
        out.append({"field": "headline", "issue": "Missing headline",
                    "suggestion": f"Aspiring {'developer' if top else 'professional'} skilled in {', '.join(top) or 'your strongest skills'}"})
    elif len(p.headline) < 25:
        out.append({"field": "headline", "issue": "Headline is very short",
                    "suggestion": f"{p.headline} | {' · '.join(top)}" if top else p.headline})
    about = (p.about or "") if p else ""
    if len(about) < 120:
        out.append({"field": "about", "issue": "About section is short",
                    "suggestion": "Write 3–5 sentences: what you study, the problems you enjoy solving, 1–2 projects with results, and what opportunity you are looking for."})
    if len(skills) < 5:
        out.append({"field": "skills", "issue": "Few skills listed", "suggestion": "Add at least 5 skills with honest proficiency levels."})
    unevidenced = [s.skill.name for s in skills if not any(s.skill_id in (pr.skill_ids or []) for pr in projects)]
    if unevidenced:
        out.append({"field": "skills", "issue": "Skills without evidence",
                    "suggestion": f"Link projects or certificates to: {', '.join(unevidenced[:6])}. Evidenced skills carry more weight in matching."})
    for pr in projects:
        words = set(re.findall(r"[a-z]+", pr.description.lower()))
        tips = []
        if len(pr.description) < 120:
            tips.append("describe the problem, your role and the outcome")
        if not words & ACTION_VERBS:
            tips.append("start sentences with action verbs (built, designed, deployed)")
        if not re.search(r"\d", pr.description):
            tips.append("add a measurable result (users, speed, accuracy)")
        if not pr.github_url and not pr.live_url:
            tips.append("add a GitHub or live link")
        if tips:
            out.append({"field": f"project:{pr.id}", "issue": f"Project '{pr.title}' could be stronger", "suggestion": "; ".join(tips).capitalize() + "."})
    return out


def opportunity_suggestions(title: str, description: str, responsibilities: str | None, requirements: str | None,
                            required_count: int) -> list[dict]:
    out: list[dict] = []
    if len(title) < 10 or not re.search(r"(intern|developer|engineer|analyst|designer|manager|assistant|officer|associate|specialist|researcher|volunteer|trainee)", title, re.I):
        out.append({"field": "title", "issue": "Title may be unclear", "suggestion": "Use a standard role title with level, e.g. 'Junior Python Developer (Internship)'."})
    if len(description) < 200:
        out.append({"field": "description", "issue": "Description is short", "suggestion": "Explain the team, the product, what the person will learn, and the impact of the role."})
    if not responsibilities or len(responsibilities.splitlines()) < 3:
        out.append({"field": "responsibilities", "issue": "Responsibilities are not itemised", "suggestion": "List 4–6 concrete responsibilities, each starting with a verb."})
    if not requirements:
        out.append({"field": "requirements", "issue": "No qualifications listed", "suggestion": "Separate must-have requirements from nice-to-have ones."})
    if required_count == 0:
        out.append({"field": "skills", "issue": "No required skills", "suggestion": "Add 3–6 required skills so candidates can be matched transparently."})
    elif required_count > 10:
        out.append({"field": "skills", "issue": "Too many required skills", "suggestion": "Move some skills to 'preferred' to avoid discouraging good candidates."})
    if re.search(r"\b(young|age \d+|male only|female only|native speaker)\b", f"{title} {description} {requirements or ''}", re.I):
        out.append({"field": "description", "issue": "Possibly discriminatory wording",
                    "suggestion": "Remove references to age, gender or other protected characteristics unless legally required."})
    return out


def top_requested_skills(db: Session, limit: int = 10) -> list[dict]:
    rows = db.execute(
        select(Skill.name, func.count()).join(OpportunitySkill, OpportunitySkill.skill_id == Skill.id)
        .join(Opportunity, Opportunity.id == OpportunitySkill.opportunity_id)
        .where(Opportunity.status == OpportunityStatus.PUBLISHED).group_by(Skill.name)
        .order_by(func.count().desc()).limit(limit)
    ).all()
    return [{"skill": a, "count": b} for a, b in rows]
