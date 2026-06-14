"""Dynamic role expansion engine.

Accepts target roles, generates related roles using predefined mappings
and resume-driven skill extraction, removes duplicates, and returns
expanded search terms.
"""

from typing import List, Set, Dict

# Predefined role expansion map
ROLE_EXPANSION_MAP: Dict[str, List[str]] = {
    "AI Engineer": [
        "AI Engineer",
        "Machine Learning Engineer",
        "ML Engineer",
        "Generative AI Engineer",
        "LLM Engineer",
        "Applied AI Engineer",
        "AI Developer",
        "AI Research Engineer",
        "Deep Learning Engineer",
        "NLP Engineer",
        "Computer Vision Engineer",
        "MLOps Engineer",
        "Prompt Engineer",
        "AI/ML Engineer",
    ],
    "ML Engineer": [
        "Machine Learning Engineer",
        "ML Engineer",
        "AI Engineer",
        "Deep Learning Engineer",
        "MLOps Engineer",
        "Data Scientist",
        "Applied Scientist",
    ],
    "Python Developer": [
        "Python Developer",
        "Backend Developer",
        "Software Engineer",
        "Full Stack Developer",
        "Flask Developer",
        "Django Developer",
        "Python Engineer",
        "Web Developer",
        "API Developer",
    ],
    "Data Scientist": [
        "Data Scientist",
        "Data Analyst",
        "Machine Learning Engineer",
        "Applied Scientist",
        "Research Scientist",
        "Quantitative Analyst",
    ],
    "Backend Developer": [
        "Backend Developer",
        "Server-side Developer",
        "API Developer",
        "Python Developer",
        "Java Developer",
        "Node.js Developer",
        "Software Engineer",
    ],
    "Full Stack Developer": [
        "Full Stack Developer",
        "Fullstack Developer",
        "Software Engineer",
        "Web Developer",
        "Frontend Developer",
        "Backend Developer",
    ],
    "DevOps Engineer": [
        "DevOps Engineer",
        "SRE",
        "Site Reliability Engineer",
        "Platform Engineer",
        "Cloud Engineer",
        "Infrastructure Engineer",
    ],
    "Data Engineer": [
        "Data Engineer",
        "ETL Developer",
        "Big Data Engineer",
        "Analytics Engineer",
        "Pipeline Engineer",
    ],
}

# Skill-to-role suffix mapping
SKILL_ROLE_SUFFIXES: Dict[str, List[str]] = [
    "Engineer",
    "Developer",
    "Specialist",
    "Architect",
    "Lead",
]

# Skills that should trigger role generation
HIGH_VALUE_SKILLS: Set[str] = {
    "python", "llm", "rag", "generative ai", "machine learning",
    "deep learning", "nlp", "computer vision", "pytorch", "tensorflow",
    "langchain", "openai", "transformers", "bert", "gpt",
    "kubernetes", "docker", "aws", "gcp", "azure",
    "react", "node.js", "typescript", "javascript",
    "sql", "postgresql", "mongodb", "redis",
    "fastapi", "flask", "django", "spring",
    "data engineering", "etl", "spark", "kafka",
    "ci/cd", "devops", "terraform", "ansible",
    "blockchain", "web3", "solidity",
}


def _normalize(role: str) -> str:
    """Normalize a role string for deduplication."""
    return role.lower().strip().replace("-", " ").replace("/", " ")


def _deduplicate(roles: List[str]) -> List[str]:
    """Remove duplicate roles (case-insensitive)."""
    seen: Set[str] = set()
    result: List[str] = []
    for role in roles:
        norm = _normalize(role)
        if norm and norm not in seen:
            seen.add(norm)
            result.append(role.strip())
    return result


def expand_roles(target_roles: List[str]) -> List[str]:
    """Expand target roles into a comprehensive list of search terms.

    Args:
        target_roles: User-defined target roles from settings.

    Returns:
        Deduplicated list of expanded role search terms.
    """
    expanded: List[str] = []

    for role in target_roles:
        role = role.strip()
        if not role:
            continue

        # Direct map lookup (exact match)
        if role in ROLE_EXPANSION_MAP:
            expanded.extend(ROLE_EXPANSION_MAP[role])
        else:
            # Try normalized key lookup
            norm_role = _normalize(role)
            matched = False
            for key, values in ROLE_EXPANSION_MAP.items():
                if _normalize(key) == norm_role:
                    expanded.extend(values)
                    matched = True
                    break
            if not matched:
                # Fallback: add the role itself
                expanded.append(role)

    return _deduplicate(expanded)


def generate_roles_from_skills(skills: List[str]) -> List[str]:
    """Generate role search terms from resume skills.

    Args:
        skills: List of extracted skills from resume.

    Returns:
        Deduplicated list of generated role titles.
    """
    generated: List[str] = []

    for skill in skills:
        skill_norm = _normalize(skill)
        if skill_norm in HIGH_VALUE_SKILLS:
            # Title-case the skill for role generation
            skill_title = skill.title()
            for suffix in SKILL_ROLE_SUFFIXES:
                generated.append(f"{skill_title} {suffix}")

    return _deduplicate(generated)


def build_search_terms(
    target_roles: List[str],
    skills: List[str] = None,
    locations: List[str] = None,
) -> List[str]:
    """Build complete search term list combining roles and skills.

    Args:
        target_roles: Base target roles from user profile.
        skills: Optional resume-extracted skills.
        locations: Optional target locations.

    Returns:
        Flat list of search terms (roles + generated roles).
        Locations are NOT appended here; they are handled by search
        engines separately.
    """
    terms: List[str] = []

    # Expand base roles
    terms.extend(expand_roles(target_roles))

    # Generate from skills if provided
    if skills:
        terms.extend(generate_roles_from_skills(skills))

    return _deduplicate(terms)
