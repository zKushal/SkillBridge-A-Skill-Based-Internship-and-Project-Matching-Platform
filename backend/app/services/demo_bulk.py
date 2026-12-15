"""Bulk sample data: many verified organizations with published internships, and many students with skills.

Used by ``python -m app.cli demo-data --orgs N --students M``. Names and text read like real listings; every record is
flagged ``is_demo=true`` in the database, so ``remove-demo-data`` deletes all of it and nothing else. The generator is
seeded, so the same arguments always produce the same organizations, internships and students.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

ORG_PREFIXES = [
    "Everest", "Annapurna", "Himalaya", "Sagarmatha", "Lumbini", "Gandaki", "Koshi", "Bagmati", "Karnali", "Mustang",
    "Rara", "Phewa", "Langtang", "Makalu", "Kanchenjunga", "Manaslu", "Dhaulagiri", "Janakpur", "Gorkha", "Ilam",
]
ORG_SUFFIXES = [
    "Tech Labs", "Software", "Digital", "Data Systems", "Cloud Solutions", "Innovations", "Infotech", "Code Works",
    "AI Studio", "Web Services", "Analytics", "Cyber Security", "Mobile Apps", "IT Solutions", "Design Studio",
]
ORG_TYPES = ["startup", "company", "it_organization", "company", "startup", "research", "ngo", "educational"]
ORG_SIZES = ["1-10", "11-50", "51-200", "201-500"]
CITIES = [
    ("Kathmandu", "Bagmati"), ("Lalitpur", "Bagmati"), ("Bhaktapur", "Bagmati"), ("Pokhara", "Gandaki"),
    ("Biratnagar", "Koshi"), ("Butwal", "Lumbini"), ("Bharatpur", "Bagmati"), ("Dharan", "Koshi"),
]


@dataclass(frozen=True)
class Role:
    title: str
    industry: str
    required: tuple[str, ...]
    preferred: tuple[str, ...]
    stipend: int


# Every skill name below is in the seeded taxonomy (app/ai/taxonomy_seed.py).
ROLES = [
    Role("Python Developer Intern", "Software", ("Python", "SQL", "Git"), ("Django", "REST API Development"), 15000),
    Role("Frontend Developer Intern", "Software", ("HTML", "CSS", "JavaScript", "React"), ("TypeScript", "Tailwind CSS"), 15000),
    Role("Backend Developer Intern", "Software", ("Node.js", "Express.js", "MongoDB"), ("Docker", "REST API Development"), 18000),
    Role("Full Stack Developer Intern", "Software", ("JavaScript", "React", "Node.js", "SQL"), ("Next.js", "Git"), 20000),
    Role("Data Analyst Intern", "Data and Analytics", ("SQL", "Microsoft Excel", "Data Analysis"), ("Power BI", "Python"), 15000),
    Role("Data Science Intern", "Data and Analytics", ("Python", "Pandas", "Statistics"), ("Machine Learning", "NumPy"), 20000),
    Role("Machine Learning Intern", "Artificial Intelligence", ("Python", "Machine Learning", "scikit-learn"), ("Deep Learning", "PyTorch"), 25000),
    Role("AI Research Intern", "Artificial Intelligence", ("Python", "Deep Learning", "Natural Language Processing"), ("Large Language Models", "PyTorch"), 25000),
    Role("Mobile App Developer Intern", "Mobile", ("Flutter", "Dart"), ("Firebase", "Git"), 18000),
    Role("Android Developer Intern", "Mobile", ("Kotlin", "Android Development"), ("Firebase", "Git"), 18000),
    Role("React Native Developer Intern", "Mobile", ("JavaScript", "React Native"), ("TypeScript", "Redux"), 18000),
    Role("UI/UX Design Intern", "Design", ("Figma", "UI Design", "UX Design"), ("Wireframing and Prototyping", "Adobe XD"), 12000),
    Role("Graphic Design Intern", "Design", ("Graphic Design", "Figma"), ("UI Design", "Communication"), 10000),
    Role("QA Engineer Intern", "Software Testing", ("Software Testing", "Test Automation"), ("Selenium", "API Testing"), 15000),
    Role("Test Automation Intern", "Software Testing", ("JavaScript", "Playwright", "Test Automation"), ("Cypress", "CI/CD"), 15000),
    Role("DevOps Intern", "Cloud and DevOps", ("Linux", "Docker", "Git"), ("Kubernetes", "CI/CD"), 20000),
    Role("Cloud Engineer Intern", "Cloud and DevOps", ("Cloud Computing", "Amazon Web Services", "Linux"), ("Terraform", "Docker"), 22000),
    Role("Cybersecurity Intern", "Cyber Security", ("Cybersecurity", "Computer Networking", "Linux"), ("Penetration Testing", "Python"), 18000),
    Role("Network Administrator Intern", "Networking", ("Computer Networking", "TCP/IP", "Windows Server"), ("Cisco Networking", "Linux"), 15000),
    Role("Java Developer Intern", "Software", ("Java", "Object-Oriented Programming", "SQL"), ("Spring Boot", "Git"), 18000),
    Role("PHP Laravel Developer Intern", "Software", ("PHP", "Laravel", "MySQL"), ("JavaScript", "Git"), 15000),
    Role(".NET Developer Intern", "Software", ("C#", "ASP.NET Core", "Microsoft SQL Server"), ("Git", "REST API Development"), 18000),
    Role("Database Administrator Intern", "Data and Analytics", ("SQL", "PostgreSQL", "Database Design"), ("Linux", "MySQL"), 16000),
    Role("Digital Marketing Intern", "Marketing", ("Digital Marketing", "Content Writing"), ("Communication", "Data Analysis"), 10000),
    Role("Business Intelligence Intern", "Data and Analytics", ("SQL", "Power BI", "Data Visualization"), ("Tableau", "Microsoft Excel"), 16000),
]

# Student tracks: a pool of technical skills a student on that track tends to have.
TRACKS = [
    ("Aspiring web developer", ["HTML", "CSS", "JavaScript", "React", "Node.js", "Express.js", "TypeScript", "Git", "MongoDB", "Next.js", "Tailwind CSS", "SQL"]),
    ("Python and data enthusiast", ["Python", "SQL", "Pandas", "NumPy", "Statistics", "Data Analysis", "Microsoft Excel", "Power BI", "Data Visualization", "Git"]),
    ("Machine learning student", ["Python", "Machine Learning", "scikit-learn", "Deep Learning", "PyTorch", "TensorFlow", "NumPy", "Pandas", "Natural Language Processing", "Statistics"]),
    ("Mobile app developer", ["Flutter", "Dart", "Firebase", "Kotlin", "Android Development", "JavaScript", "React Native", "Git", "Redux"]),
    ("UI/UX designer", ["Figma", "UI Design", "UX Design", "Wireframing and Prototyping", "Adobe XD", "Graphic Design", "HTML", "CSS"]),
    ("Software tester", ["Software Testing", "Test Automation", "Selenium", "API Testing", "Playwright", "Cypress", "JavaScript", "Python", "Jest"]),
    ("Cloud and DevOps learner", ["Linux", "Docker", "Git", "Kubernetes", "CI/CD", "Amazon Web Services", "Cloud Computing", "Terraform", "Bash", "Python"]),
    ("Networking and security student", ["Computer Networking", "TCP/IP", "Linux", "Cybersecurity", "Penetration Testing", "Windows Server", "Cisco Networking", "Python", "Network Security"]),
    ("Backend developer", ["Java", "Spring Boot", "Object-Oriented Programming", "SQL", "PHP", "Laravel", "MySQL", "C#", "ASP.NET Core", "PostgreSQL", "Database Design", "Git", "REST API Development"]),
    ("Business and marketing student", ["Digital Marketing", "Content Writing", "Microsoft Excel", "Data Analysis", "Power BI", "Communication"]),
]
SOFT_SKILLS = ["Communication", "Teamwork", "Problem Solving", "Time Management", "English Language", "Presentation Skills"]
PROFICIENCIES = ["beginner", "intermediate", "intermediate", "advanced", "advanced", "expert"]

FIRST_NAMES = [
    "Aarav", "Aashish", "Abhishek", "Anisha", "Anjali", "Bibek", "Bimala", "Binita", "Deepak", "Dipika", "Ganesh", "Gita",
    "Hari", "Ishan", "Jenisha", "Kabita", "Kiran", "Kritika", "Laxmi", "Manish", "Nabin", "Nirajan", "Pooja", "Prabin",
    "Pratiksha", "Rabin", "Rajesh", "Rojina", "Sabina", "Sagar", "Samir", "Sandhya", "Santosh", "Sarita", "Shristi",
    "Sudip", "Sujata", "Sunil", "Suman", "Tara", "Ujjwal", "Yamuna",
]
LAST_NAMES = [
    "Adhikari", "Bhandari", "Bhattarai", "Gurung", "Karki", "Khadka", "Lama", "Magar", "Maharjan", "Pandey", "Poudel",
    "Rai", "Sharma", "Shrestha", "Tamang", "Thapa", "Basnet", "Joshi",
]
UNIVERSITIES = ["Bagmati Institute of Technology", "Himalayan College of Engineering", "Phewa Institute of IT",
                "Koshi Technical College", "Lumbini College of Computing"]
DEGREES = ["BSc CSIT", "BE Computer", "BIT", "BCA", "BE Electronics", "BBA"]


def org_specs(n: int, rng: random.Random) -> list[dict]:
    names = [f"{p} {s}" for s in ORG_SUFFIXES for p in ORG_PREFIXES]
    rng.shuffle(names)
    if n > len(names):
        raise ValueError(f"At most {len(names)} demo organizations can be generated.")
    out = []
    for i in range(n):
        role = ROLES[i % len(ROLES)]
        city, province = CITIES[i % len(CITIES)]
        out.append({
            "index": i + 1, "name": names[i], "role": role, "city": city, "province": province,
            "org_type": ORG_TYPES[i % len(ORG_TYPES)], "size": rng.choice(ORG_SIZES),
            "arrangement": ["hybrid", "onsite", "remote"][i % 3], "duration": rng.choice([3, 3, 6, 6, 4]),
        })
    return out


def student_specs(n: int, rng: random.Random) -> list[dict]:
    combos = [(f, l) for f in FIRST_NAMES for l in LAST_NAMES]
    rng.shuffle(combos)
    out = []
    for i in range(n):
        first, last = combos[i % len(combos)]
        headline, pool = TRACKS[i % len(TRACKS)]
        tech = rng.sample(pool, k=min(len(pool), rng.randint(4, 7)))
        soft = rng.sample(SOFT_SKILLS, k=rng.randint(1, 3))
        skills = {s: rng.choice(PROFICIENCIES) for s in tech + [s for s in soft if s not in tech]}
        city, _ = CITIES[rng.randrange(len(CITIES))]
        out.append({
            "index": i + 1, "name": f"{first} {last}", "headline": headline, "skills": skills, "city": city,
            "university": rng.choice(UNIVERSITIES), "degree": rng.choice(DEGREES), "start_year": rng.choice([2021, 2022, 2023, 2024]),
        })
    return out


# Extra jobs (--jobs): type, title pattern, experience level, pay range (NPR) and frequency.
JOB_TYPES = [
    ("full_time", "{level} {base}", "entry", (35000, 90000), "monthly", None),
    ("full_time", "{base}", "junior", (45000, 120000), "monthly", None),
    ("part_time", "Part-time {base}", "entry", (15000, 40000), "monthly", None),
    ("remote_job", "Remote {base}", "junior", (40000, 110000), "monthly", None),
    ("internship", "{base} Intern", "none", (8000, 25000), "monthly", 3),
    ("training", "{base} Trainee", "none", (5000, 15000), "monthly", 6),
    ("apprenticeship", "{base} Apprentice", "none", (10000, 25000), "monthly", 12),
    ("freelance", "Freelance {base}", "junior", (20000, 150000), "one_time", 2),
]
LEVELS = ["Junior", "Associate", "Graduate"]
JOB_NAMES = {
    "Data Science": "Data Scientist", "Machine Learning": "Machine Learning Engineer", "AI Research": "AI Researcher",
    "UI/UX Design": "UI/UX Designer", "Graphic Design": "Graphic Designer", "Cybersecurity": "Cybersecurity Analyst",
    "Digital Marketing": "Digital Marketing Executive", "Business Intelligence": "Business Intelligence Analyst",
    "Test Automation": "Test Automation Engineer", "DevOps": "DevOps Engineer",
}
BLURBS = [
    "You will build and ship features with a small, friendly team and get regular code reviews.",
    "Day to day you will pair with senior colleagues, write clean, tested code and take part in planning.",
    "We value curiosity and steady learning; training and mentoring are part of the role.",
    "You will own small projects end to end, from requirements to release, with support from the team.",
    "Flexible hours, a learning budget and a clear path to a permanent position for strong performers.",
]


def job_spec(rng: random.Random, industry: str | None) -> dict:
    same = [r for r in ROLES if r.industry == industry]
    role = rng.choice(same) if same and rng.random() < 0.6 else rng.choice(ROLES)
    base = role.title.removesuffix(" Intern")
    base = JOB_NAMES.get(base, base)
    typ, pattern, exp, (lo, hi), freq, months = rng.choice(JOB_TYPES)
    if typ == "internship":
        pattern = role.title
    pay_min = round(rng.randint(lo, hi), -3)
    return {
        "role": role, "type": typ, "title": pattern.format(level=rng.choice(LEVELS), base=base), "experience": exp,
        "compensation": "paid", "pay_min": pay_min, "pay_max": round(pay_min * rng.choice([1.2, 1.3, 1.5]), -3),
        "frequency": freq, "duration": f"{months} months" if months else "Permanent", "duration_months": months,
        "arrangement": "remote" if typ == "remote_job" else rng.choice(["onsite", "hybrid", "remote"]),
        "blurb": rng.choice(BLURBS),
    }


# Project and event listings (--per-type). Each type has title patterns, description, pay and duration.
PROJECT_TYPES = ["research_project", "software_project", "open_source", "hackathon", "competition", "collaborative_project"]
AREAS = {
    "Software": "Web Platforms", "Artificial Intelligence": "Machine Learning", "Data and Analytics": "Data Analytics",
    "Mobile": "Mobile Apps", "Design": "User Experience", "Software Testing": "Software Quality",
    "Cloud and DevOps": "Cloud Infrastructure", "Cyber Security": "Cybersecurity", "Networking": "Network Systems",
    "Marketing": "Digital Marketing",
}
THEMES = ["Agriculture", "Healthcare", "Education", "Tourism", "Disaster Response", "Public Transport", "Local Languages",
          "Small Businesses", "Clean Energy", "Water Management", "Financial Inclusion", "Air Quality"]
APPS = ["Clinic Appointment System", "School Management Portal", "Farmers' Market App", "Trekking Route Planner",
        "Bus Tracking App", "Library Catalogue", "Blood Donor Network", "Event Ticketing Platform", "Expense Tracker",
        "Job Board for Graduates", "Hotel Booking System", "Online Learning Portal", "Ride Sharing App",
        "Inventory Manager for Shops", "Volunteer Coordination App", "Recipe Sharing Site", "Weather Alert Service",
        "Community Health Dashboard", "Digital Attendance System", "Second-hand Book Exchange"]
OSS = ["Nepali Language Toolkit", "Offline Maps Library", "Accessible UI Component Kit", "Open Data Portal",
       "Devanagari OCR Engine", "Earthquake Alert SDK", "Open Health Records", "Bikram Sambat Date Library",
       "Mobile Payments SDK", "Open Agriculture Sensor Hub", "Static Site Generator", "Translation Memory Server"]
EVENT_ORDINALS = ["Spring", "Summer", "Autumn", "Winter"]


def project_spec(rng: random.Random, industry: str | None, kind: str, city: str | None) -> dict:
    same = [r for r in ROLES if r.industry == industry]
    role = rng.choice(same) if same and rng.random() < 0.6 else rng.choice(ROLES)
    area = AREAS.get(role.industry, "Technology")
    theme, app = rng.choice(THEMES), rng.choice(APPS)
    city = city or "Kathmandu"
    spec = {"role": role, "type": kind, "experience": "none", "arrangement": rng.choice(["onsite", "hybrid", "remote"]),
            "blurb": "", "frequency": None, "pay_min": None, "pay_max": None, "compensation": "unpaid"}
    if kind == "research_project":
        months = rng.choice([3, 4, 6])
        spec.update(
            title=rng.choice([f"Research Project: {area} for {theme}", f"{area} Research Assistant ({theme})",
                              f"Research on {area} in {theme}"]),
            description=("{org} is running a research project on " + f"{area.lower()} for {theme.lower()}. "
                         "Students will review literature, collect and analyse data, build prototypes and co-author "
                         "a short report with the research team in {city}."),
            compensation="paid", pay_min=round(rng.randint(8000, 20000), -3), frequency="monthly",
            duration=f"{months} months", duration_months=months)
    elif kind == "software_project":
        months = rng.choice([2, 3, 4])
        spec.update(
            title=rng.choice([f"Software Project: {app}", f"Build a {app}", f"{app} Development Project"]),
            description=("{org} is looking for students to build a " + f"{app.lower()}. "
                         f"You will work with {', '.join(role.required)} to design, build and test the product, "
                         "with weekly reviews from our engineers."),
            compensation=rng.choice(["paid", "unpaid", "negotiable"]), duration=f"{months} months", duration_months=months)
        if spec["compensation"] == "paid":
            spec.update(pay_min=round(rng.randint(10000, 40000), -3), frequency="one_time")
    elif kind == "open_source":
        project = rng.choice(OSS)
        spec.update(
            title=rng.choice([f"Open Source Contributor: {project}", f"Contribute to {project}",
                              f"{project}: Open Source Mentorship"]),
            description=("{org} maintains " + f"{project}, an open source project. Contributors fix issues, write "
                         "documentation and tests, and add features under the guidance of maintainers. "
                         "Great for building a public portfolio."),
            arrangement="remote", duration="Ongoing", duration_months=None)
    elif kind == "hackathon":
        days = rng.choice([1, 2, 3])
        spec.update(
            title=rng.choice([f"{city} {theme} Hackathon 2027", f"{rng.choice(EVENT_ORDINALS)} Hack: {area} for {theme}",
                              f"{theme} Innovation Hackathon"]),
            description=("A " + f"{days}-day hackathon hosted by " + "{org} in {city}. " + f"Teams of 2 to 5 build "
                         f"solutions for {theme.lower()} using {area.lower()}. Mentors, meals and prizes for the top teams."),
            compensation="performance_based", pay_min=round(rng.randint(25000, 150000), -3), frequency="one_time",
            arrangement="onsite", duration=f"{days} day{'s' if days > 1 else ''}", duration_months=None,
            vacancies=rng.choice([40, 60, 80, 100]))
    elif kind == "competition":
        spec.update(
            title=rng.choice([f"{area} Challenge 2027: {theme}", f"National {area} Competition",
                              f"{theme} Data Challenge", f"{rng.choice(EVENT_ORDINALS)} {area} Contest"]),
            description=("{org} invites students to compete in a challenge on " + f"{area.lower()} applied to "
                         f"{theme.lower()}. Submit your solution online; finalists present to a jury of industry experts."),
            compensation="performance_based", pay_min=round(rng.randint(20000, 100000), -3), frequency="one_time",
            arrangement="remote", duration="1 month", duration_months=1, vacancies=rng.choice([50, 100, 200]))
    elif kind == "collaborative_project":
        months = rng.choice([2, 3, 6])
        spec.update(
            title=rng.choice([f"Collaborative Project: {app}", f"Team Project: {area} for {theme}",
                              f"Join a Student Team: {app}"]),
            description=("A cross-functional student team, supported by {org}, " + f"is building a {app.lower()}. "
                         "We need developers, designers and testers; you will collaborate on planning, code and presentations."),
            duration=f"{months} months", duration_months=months, vacancies=rng.randint(3, 8))
    else:
        raise ValueError(f"Unknown project type {kind}")
    if spec["pay_min"]:
        spec["pay_max"] = spec["pay_min"] if spec["frequency"] == "one_time" else round(spec["pay_min"] * 1.3, -3)
    return spec
