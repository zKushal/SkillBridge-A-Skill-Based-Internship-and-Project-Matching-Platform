"""Skill-gap analysis, learning roadmap, project-idea generation and writing assistants.

Everything here works locally with deterministic rules and the curated taxonomy. An optional LLM adapter
(app.ai.llm) can enrich text when configured; outputs are always returned as suggestions, never saved silently.
"""
from __future__ import annotations

import random
import re
import uuid
from collections import Counter

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import llm
from app.models.enums import Difficulty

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


def _serialize_idea(idea: ProjectIdea, use_skills: set[str], score: float = 5.0) -> dict:
    uses = sorted(s for s in (idea.required_skills or []) + (idea.technologies or []) if s.lower() in use_skills)
    new = sorted({s for s in (idea.skills_learned or []) + (idea.technologies or []) if s.lower() not in use_skills})
    return {
        "id": str(idea.id),
        "title": idea.title,
        "problem_statement": idea.problem_statement,
        "description": idea.description,
        "technologies": idea.technologies or [],
        "required_skills": idea.required_skills or [],
        "difficulty": idea.difficulty.value,
        "objectives": idea.objectives or [],
        "modules": idea.modules or [],
        "development_steps": idea.steps or [],
        "expected_outcome": idea.expected_outcome,
        "skills_learned": idea.skills_learned or [],
        "domain": idea.domain,
        "personalization": {"uses_your_skills": uses, "new_skills": new[:8], "relevance": round(score, 2)},
    }


_SCENARIOS = [
    ("Smart Campus", "university students and campus administrators"),
    ("Local Clinic", "small healthcare clinics and patients"),
    ("Neighborhood Market", "local shopkeepers and community buyers"),
    ("Freelance Studio", "independent contractors and small agencies"),
    ("Civic Feedback", "municipal teams and local residents"),
    ("Supply Chain", "regional distributors and warehouse managers"),
    ("Eco-Commute", "daily commuters and transit planners"),
    ("Event Logistics", "community organizers and venue coordinators"),
    ("Agri-Connect", "smallholder farmers and local cooperatives"),
    ("Micro-Learning", "self-paced learners and peer mentors"),
    ("Hostel & Housing", "student tenants and property managers"),
    ("Volunteer Dispatch", "non-profit coordinators and field volunteers"),
    ("Smart Library", "librarians and university researchers"),
    ("Fleet Maintenance", "logistics operators and vehicle mechanics"),
    ("Energy Audit", "facility managers and sustainability teams"),
    ("Micro-Credit", "community savings groups and borrowers"),
    ("Disaster Alert", "local emergency responders and residents"),
    ("Tele-Consult", "rural patients and specialist doctors"),
    ("Skill Exchange", "peer learners and community instructors"),
    ("Waste & Recycling", "municipal sanitation crews and households"),
    ("Exam Prep", "competitive exam aspirants and tutors"),
    ("Inventory Pulse", "retail store owners and suppliers"),
    ("Job Readiness", "graduating students and career counselors"),
    ("Water Quality", "environmental monitors and local authorities"),
    ("Artisan Hub", "local craftspeople and online buyers"),
]

_SYSTEM_ARCH = {
    "beginner": [
        ("Tracker & Dashboard", "a clean CRUD web application with role-based views, search/filtering, and CSV export"),
        ("Booking & Queue Manager", "an appointment and queue scheduling portal with status notifications and history"),
        ("Resource Directory & Review Hub", "a searchable directory with ratings, bookmarks, and moderation workflows"),
    ],
    "intermediate": [
        ("Automated Workflow & Analytics Engine", "a multi-role platform with REST APIs, background job processing, and interactive analytics"),
        ("Real-Time Collaboration & Alert Portal", "an event-driven application with live status updates, audit logs, and automated reporting"),
        ("Smart Matching & Recommendation Hub", "a data-driven matching platform with scoring rules, saved shortlists, and performance metrics"),
    ],
    "advanced": [
        ("Distributed Event-Driven Microservice Platform", "a fault-tolerant system with async queues, caching, observability, and role-scoped APIs"),
        ("AI-Assisted Decision & Forecasting Suite", "an end-to-end pipeline combining structured storage, ML/heuristic scoring, and explainable dashboards"),
        ("Multi-Tenant SaaS Operations Console", "a multi-tenant architecture with isolated data, webhook integrations, and automated SLA monitoring"),
    ],
}


def _synthesize_unique_ideas(
    *,
    skills: list[str],
    technologies: list[str],
    learning_goals: list[str],
    domain: str | None,
    career_objective: str | None,
    target_levels: list[str],
    exclude_titles: set[str],
    limit_per_level: int,
) -> list[dict]:
    domain_label = (domain or "Software").strip()
    career_label = (career_objective or "software engineering").strip()
    core_skills = skills or ["Python", "SQL", "React"]
    tech_stack = list(dict.fromkeys([*core_skills, *technologies, *learning_goals]))[:6]
    learn_targets = learning_goals or technologies or ["API Design", "Testing", "Deployment"]

    scenarios = list(_SCENARIOS)
    random.shuffle(scenarios)
    results: list[dict] = []

    for lvl in target_levels:
        archs = list(_SYSTEM_ARCH.get(lvl, _SYSTEM_ARCH["beginner"]))
        random.shuffle(archs)
        count = 0
        for scen_name, audience in scenarios:
            if count >= limit_per_level:
                break
            arch_name, arch_desc = archs[count % len(archs)]
            title = f"{scen_name} {arch_name} ({domain_label})"
            if title.lower() in exclude_titles:
                continue
            exclude_titles.add(title.lower())
            count += 1
            results.append({
                "title": title,
                "domain": domain_label.lower()[:80],
                "difficulty": lvl,
                "problem_statement": f"{audience.capitalize()} struggle with fragmented spreadsheets and manual coordination in {domain_label.lower()}.",
                "description": (
                    f"Build {arch_desc} tailored for {audience}, using {', '.join(core_skills[:3])}"
                    + (f" while learning {', '.join(learn_targets[:2])}" if learn_targets else "")
                    + f". Designed to strengthen your portfolio toward {career_label}."
                ),
                "technologies": tech_stack,
                "required_skills": core_skills[:5],
                "objectives": [
                    f"Design a clean data model and APIs using {', '.join(core_skills[:2])}.",
                    f"Implement core {lvl}-level workflows for {audience}.",
                    f"Practice {', '.join(learn_targets[:2])} with automated tests.",
                ],
                "modules": [
                    "Authentication & Role-Based Access",
                    f"Core {scen_name} Management Module",
                    "Search, Filtering & Analytics View",
                    "Testing & Deployment Pipeline",
                ],
                "development_steps": [
                    f"Set up repository, database schema, and environment with {', '.join(tech_stack[:3])}.",
                    "Build and test the core backend endpoints and validation rules.",
                    "Implement the responsive frontend views and connect them to the API.",
                    "Add unit/integration tests and deploy a live demo with README documentation.",
                ],
                "expected_outcome": f"A deployed, portfolio-ready {lvl} {domain_label} project demonstrating {', '.join(tech_stack[:4])}.",
                "skills_learned": learn_targets[:5],
                "career_objectives": [career_label[:80]],
            })
    return results


def generate_project_ideas(db: Session, user_id: uuid.UUID, *, skills: list[str], domain: str | None,
                           difficulty: str | None, career_objective: str | None, technologies: list[str],
                           learning_goals: list[str], limit_per_level: int = 20) -> dict:
    profile_skills = [s.skill.name for s in student_skill_map(db, user_id).values()]
    effective_skills = skills or profile_skills
    use_skills = {s.lower() for s in effective_skills}

    target_levels = [difficulty] if difficulty in ("beginner", "intermediate", "advanced") else ["beginner", "intermediate", "advanced"]
    existing_titles = {
        t.lower()
        for t in db.scalars(select(ProjectIdea.title).where(ProjectIdea.generated_for == user_id)).all()
    }

    generated_raw: list[dict] = []
    source_label = "ai"

    if llm.available():
        prompt = (
            f"Generate {limit_per_level} unique, real-world project ideas for EACH of these difficulty levels: {', '.join(target_levels)}.\n"
            f"Student skills to use: {', '.join(effective_skills) or 'general programming'}.\n"
            f"Preferred technologies/skills to learn: {', '.join(technologies + learning_goals) or 'modern web/cloud'}.\n"
            f"Domain: {domain or 'Software'}.\n"
            f"Career objective: {career_objective or 'Software Engineer'}.\n"
            f"DO NOT repeat or closely paraphrase any of these previously generated titles: {', '.join(sorted(existing_titles)[:40]) or 'none'}.\n"
            "Return JSON with key 'ideas' containing a list of objects, each with: "
            "title, domain, difficulty (one of beginner/intermediate/advanced), problem_statement, description, "
            "technologies (list), required_skills (list), objectives (list), modules (list), development_steps (list), "
            "expected_outcome (string), skills_learned (list)."
        )
        res = llm.complete_json(
            "You are an expert technical mentor who designs unique, practical, real-world software project ideas.",
            prompt,
        )
        if res and isinstance(res.get("ideas"), list):
            for item in res["ideas"]:
                title = str(item.get("title") or "").strip()
                lvl = str(item.get("difficulty") or "").lower()
                if title and title.lower() not in existing_titles and lvl in target_levels:
                    existing_titles.add(title.lower())
                    generated_raw.append(item)
            source_label = "llm"

    if not generated_raw:
        generated_raw = _synthesize_unique_ideas(
            skills=effective_skills,
            technologies=technologies,
            learning_goals=learning_goals,
            domain=domain,
            career_objective=career_objective,
            target_levels=target_levels,
            exclude_titles=existing_titles,
            limit_per_level=limit_per_level,
        )
        source_label = "generated"

    levels: dict[str, list[dict]] = {"beginner": [], "intermediate": [], "advanced": []}
    for item in generated_raw:
        lvl_str = str(item.get("difficulty") or "beginner").lower()
        if lvl_str not in levels:
            lvl_str = target_levels[0]
        idea = ProjectIdea(
            title=str(item["title"])[:200],
            problem_statement=str(item.get("problem_statement") or ""),
            description=str(item.get("description") or ""),
            domain=str(item.get("domain") or domain or "software")[:80],
            difficulty=Difficulty(lvl_str),
            technologies=list(item.get("technologies") or [])[:10],
            required_skills=list(item.get("required_skills") or [])[:10],
            objectives=list(item.get("objectives") or [])[:6],
            modules=list(item.get("modules") or [])[:6],
            steps=list(item.get("development_steps") or item.get("steps") or [])[:8],
            expected_outcome=str(item.get("expected_outcome") or ""),
            skills_learned=list(item.get("skills_learned") or [])[:10],
            career_objectives=list(item.get("career_objectives") or ([career_objective[:80]] if career_objective else [])),
            is_published=False,
            source=source_label,
            created_by=user_id,
            generated_for=user_id,
        )
        db.add(idea)
        db.flush()
        levels[lvl_str].append(_serialize_idea(idea, use_skills, score=5.0))

    db.commit()
    return {
        "levels": levels,
        "notice": GUIDANCE_NOTICE,
        "source": "AI-generated unique project ideas" if source_label == "llm" else "AI-personalised unique project ideas",
    }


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
