"""Curated technology skill dictionary with aliases.

Extraction is deterministic and explainable: a skill is reported only when
its name or a known alias appears in the text with word boundaries.
No demographic fields are ever read or used anywhere in this project.
"""
from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    aliases: tuple[str, ...] = ()


# name, category, aliases
_RAW: list[tuple[str, str, tuple[str, ...]]] = [
    # Languages
    ("Python", "language", ("python3",)),
    ("Java", "language", ()),
    ("JavaScript", "language", ("js", "ecmascript")),
    ("TypeScript", "language", ("ts",)),
    ("Go", "language", ("golang",)),
    ("Rust", "language", ()),
    ("C++", "language", ("cpp",)),
    ("C#", "language", ("csharp",)),
    ("SQL", "language", ()),
    ("Kotlin", "language", ()),
    ("Swift", "language", ()),
    ("PHP", "language", ()),
    ("Ruby", "language", ()),
    ("Scala", "language", ()),
    ("R", "language", ()),
    # Frontend / mobile
    ("React", "frontend", ("reactjs", "react.js")),
    ("React Native", "frontend", ()),
    ("Angular", "frontend", ("angularjs",)),
    ("Vue", "frontend", ("vuejs", "vue.js")),
    ("Next.js", "frontend", ("nextjs",)),
    ("HTML", "frontend", ("html5",)),
    ("CSS", "frontend", ("css3",)),
    ("Tailwind CSS", "frontend", ("tailwind",)),
    ("Expo", "frontend", ()),
    # Backend
    ("Node.js", "backend", ("nodejs", "node")),
    ("Spring Boot", "backend", ("springboot",)),
    ("Spring", "backend", ()),
    ("Django", "backend", ()),
    ("Flask", "backend", ()),
    ("FastAPI", "backend", ()),
    ("Express", "backend", ("expressjs", "express.js")),
    ("REST API", "backend", ("rest", "restful", "rest apis", "rest api")),
    ("GraphQL", "backend", ()),
    ("gRPC", "backend", ()),
    ("Microservices", "backend", ("microservice",)),
    ("Kafka", "backend", ("apache kafka",)),
    ("RabbitMQ", "backend", ()),
    ("Redis", "backend", ()),
    # Data
    ("PostgreSQL", "data", ("postgres",)),
    ("MySQL", "data", ()),
    ("MongoDB", "data", ("mongo",)),
    ("DynamoDB", "data", ()),
    ("SQLite", "data", ()),
    ("Elasticsearch", "data", ()),
    ("Spark", "data", ("apache spark", "pyspark")),
    ("Airflow", "data", ("apache airflow",)),
    ("dbt", "data", ()),
    ("Snowflake", "data", ()),
    ("Pandas", "data", ()),
    ("NumPy", "data", ()),
    # Cloud / DevOps
    ("AWS", "cloud", ("amazon web services",)),
    ("Azure", "cloud", ("microsoft azure",)),
    ("GCP", "cloud", ("google cloud", "google cloud platform")),
    ("Docker", "devops", ()),
    ("Kubernetes", "devops", ("k8s",)),
    ("Terraform", "devops", ()),
    ("CI/CD", "devops", ("ci cd", "continuous integration", "continuous delivery")),
    ("GitHub Actions", "devops", ()),
    ("Jenkins", "devops", ()),
    ("Linux", "devops", ()),
    ("Git", "devops", ()),
    # AI / ML
    ("Machine Learning", "ai", ("ml",)),
    ("Deep Learning", "ai", ()),
    ("NLP", "ai", ("natural language processing",)),
    ("LLM", "ai", ("large language model", "large language models", "llms")),
    ("RAG", "ai", ("retrieval augmented generation", "retrieval-augmented generation")),
    ("LangChain", "ai", ()),
    ("LangGraph", "ai", ()),
    ("PyTorch", "ai", ()),
    ("TensorFlow", "ai", ()),
    ("scikit-learn", "ai", ("sklearn",)),
    ("Pinecone", "ai", ()),
    ("Vector Database", "ai", ("vector databases", "vector db")),
    ("Prompt Engineering", "ai", ()),
    ("Computer Vision", "ai", ()),
    ("Generative AI", "ai", ("genai", "gen ai")),
    ("Embeddings", "ai", ("embedding",)),
    ("Fine-tuning", "ai", ("fine tuning", "finetuning")),
    # Practices
    ("Unit Testing", "practice", ("unit tests", "unit test")),
    ("Agile", "practice", ("scrum",)),
    ("System Design", "practice", ()),
    ("Data Structures", "practice", ()),
    ("Algorithms", "practice", ("algorithm",)),
    ("Code Review", "practice", ("code reviews",)),
    ("Mentoring", "practice", ("mentor", "mentored")),
    ("Technical Writing", "practice", ()),
    ("Accessibility", "practice", ("a11y",)),
    ("Security", "practice", ("cybersecurity", "application security")),
]

SKILLS: tuple[Skill, ...] = tuple(Skill(n, c, a) for n, c, a in _RAW)
SKILL_NAMES: tuple[str, ...] = tuple(s.name for s in SKILLS)
_BY_NAME = {s.name.lower(): s for s in SKILLS}


def _pattern(term: str) -> re.Pattern[str]:
    # Word-boundary-ish match that also works for C++, C#, Node.js, CI/CD.
    escaped = re.escape(term)
    return re.compile(r"(?<![A-Za-z0-9])" + escaped + r"(?![A-Za-z0-9])", re.IGNORECASE)


_COMPILED: list[tuple[Skill, list[re.Pattern[str]]]] = [
    (s, [_pattern(t) for t in (s.name, *s.aliases)]) for s in SKILLS
]


def canonical(name: str) -> str | None:
    """Return the canonical skill name for a name/alias, else None."""
    lowered = name.strip().lower()
    if lowered in _BY_NAME:
        return _BY_NAME[lowered].name
    for skill in SKILLS:
        if lowered in (a.lower() for a in skill.aliases):
            return skill.name
    return None


def category_of(name: str) -> str | None:
    canon = canonical(name)
    return _BY_NAME[canon.lower()].category if canon else None


def extract_skills(text: str) -> list[str]:
    """Canonical skills present in text, in dictionary order, de-duplicated.

    Longer names win over contained shorter ones where both match the same
    span (for example React Native also contains React, Spring Boot also
    contains Spring); both are still reported because each is a real,
    separately searchable skill. Callers that need strict sets can filter.
    """
    if not text:
        return []
    found: list[str] = []
    for skill, patterns in _COMPILED:
        if any(p.search(text) for p in patterns):
            found.append(skill.name)
    return found


def skill_evidence(text: str, skill: str, max_chars: int = 180) -> str | None:
    """First sentence/line in text that mentions the skill, trimmed."""
    canon = canonical(skill) or skill
    skill_obj = _BY_NAME.get(canon.lower())
    terms = (canon, *(skill_obj.aliases if skill_obj else ()))
    patterns = [_pattern(t) for t in terms]
    for raw_line in re.split(r"[\n\r]+", text or ""):
        line = raw_line.strip(" \t-•*")
        if not line:
            continue
        # Split long lines into sentences for a tighter snippet.
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            if any(p.search(sentence) for p in patterns):
                snippet = " ".join(sentence.split())
                if len(snippet) > max_chars:
                    snippet = snippet[: max_chars - 1].rstrip() + "…"
                return snippet
    return None
