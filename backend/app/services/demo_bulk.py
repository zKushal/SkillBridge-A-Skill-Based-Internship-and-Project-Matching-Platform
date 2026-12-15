"""Bulk fictional demo data: many verified organizations with published internships, and many students with skills.

Used by ``python -m app.cli demo-data --orgs N --students M``. Every record is marked ``is_demo=true``, every name is
prefixed ``[DEMO]`` and every email ends in the demo domain, so ``remove-demo-data`` deletes all of it. The generator is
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
UNIVERSITIES = ["Demo Tribhuvan Campus", "Demo Kathmandu Engineering College", "Demo Pokhara Institute",
                "Demo Purbanchal College", "Demo Lumbini Technical College"]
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
