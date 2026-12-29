"""Resume and job-description parsing: sections, experience, education,
and n-gram keyword extraction. Pure standard library, fully deterministic.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

STOPWORDS = frozenset(
    """
    a an the and or of to in for with on at by from as is are be will you your
    we our this that these those it its who what when where which while into
    over under per via etc including include includes required requirements
    preferred experience years year work working team teams role job candidate
    candidates ability able strong excellent good great new using use used
    build building develop developing design designing support supporting
    help helping ensure ensuring drive driving deliver delivering plus must
    have has had not no yes if then than such other others all any each more
    most well within across about opportunity join looking seek seeking
    responsibilities qualifications skills skill knowledge understanding
    familiar familiarity proficiency proficient degree bachelor bachelors
    master masters phd related field fields equivalent combination
    """.split()
)

EDUCATION_LEVELS = {"none": 0, "associate": 1, "bachelor": 2, "master": 3, "phd": 4}

_EDU_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("phd", re.compile(r"\b(ph\.?\s?d\.?|doctorate|doctoral)\b", re.I)),
    ("master", re.compile(r"\b(master'?s?|m\.?s\.?|m\.?tech|mba|m\.?eng)\b", re.I)),
    ("bachelor", re.compile(r"\b(bachelor'?s?|b\.?s\.?|b\.?tech|b\.?e\.?|undergraduate degree)\b", re.I)),
    ("associate", re.compile(r"\b(associate'?s? degree|a\.?s\.? degree)\b", re.I)),
]

_SECTION_HEADINGS = (
    "summary", "objective", "experience", "work experience", "employment",
    "education", "skills", "technical skills", "projects", "certifications",
    "achievements", "publications", "responsibilities", "qualifications",
    "requirements", "preferred qualifications", "about the role", "benefits",
)


@dataclass
class ParsedDocument:
    text: str
    sections: dict[str, str] = field(default_factory=dict)
    years_experience: float | None = None
    education_level: str = "none"
    word_count: int = 0


def split_sections(text: str) -> dict[str, str]:
    """Split on recognised heading lines; preamble lands in 'header'."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for line in (text or "").splitlines():
        stripped = line.strip().strip(":").strip("#").strip()
        lowered = stripped.lower()
        if lowered in _SECTION_HEADINGS and len(stripped) <= 40:
            current = lowered
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return {k: "\n".join(v).strip() for k, v in sections.items() if "\n".join(v).strip()}


def extract_years_experience(text: str) -> float | None:
    """Best explicit years-of-experience figure in the text, if any.

    Handles '5 years', '5+ years', '3 to 5 years' (takes the lower bound,
    which is how job descriptions state a minimum), and 'five years'.
    Date ranges are intentionally not guessed from, to stay honest.
    """
    if not text:
        return None
    word_numbers = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    }
    values: list[float] = []
    for m in re.finditer(
        r"(\d+(?:\.\d+)?)\s*(?:\+|to\s+\d+(?:\.\d+)?|-\s*\d+(?:\.\d+)?)?\s*(?:years?|yrs?)\b",
        text, re.I,
    ):
        values.append(float(m.group(1)))
    for m in re.finditer(r"\b(" + "|".join(word_numbers) + r")\s+years?\b", text, re.I):
        values.append(float(word_numbers[m.group(1).lower()]))
    if not values:
        return None
    # A resume states its own total once; a JD states a minimum. In both
    # cases the largest explicit figure is the headline number people mean,
    # except ranges where the regex already captured the lower bound.
    return max(values)


def extract_education_level(text: str) -> str:
    """Highest education level mentioned: phd/master/bachelor/associate/none."""
    for level, pattern in _EDU_PATTERNS:
        if pattern.search(text or ""):
            return level
    return "none"


def required_education_level(jd_text: str) -> str:
    """Education a JD asks for. 'Bachelor or Master' means bachelor suffices,
    so this returns the LOWEST level mentioned in a requirement-like line,
    falling back to the highest mention when no such line exists."""
    levels_found: list[str] = []
    for line in (jd_text or "").splitlines():
        lowered = line.lower()
        if any(w in lowered for w in ("degree", "bachelor", "master", "phd", "education")):
            for level, pattern in _EDU_PATTERNS:
                if pattern.search(line):
                    levels_found.append(level)
    if levels_found:
        return min(levels_found, key=lambda lv: EDUCATION_LEVELS[lv])
    return extract_education_level(jd_text)


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z][a-z0-9+#.]*", (text or "").lower())


def extract_keywords(text: str, top_n: int = 30) -> list[tuple[str, int]]:
    """Most frequent content unigrams and bigrams, stopwords removed.

    Returns (keyword, count) pairs sorted by count then alphabetically,
    so output is stable across runs.
    """
    tokens = [t.strip(".") for t in tokenize(text)]
    tokens = [t for t in tokens if len(t) > 2 and t not in STOPWORDS]
    counts: Counter[str] = Counter(tokens)
    for a, b in zip(tokens, tokens[1:]):
        counts[f"{a} {b}"] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return ranked[:top_n]


def keyword_coverage(jd_keywords: list[tuple[str, int]], resume_text: str) -> tuple[list[str], list[str]]:
    """Split JD keywords into (present in resume, missing from resume)."""
    lowered = " " + " ".join(tokenize(resume_text)) + " "
    present, missing = [], []
    for keyword, _count in jd_keywords:
        if f" {keyword} " in lowered or keyword in lowered:
            present.append(keyword)
        else:
            missing.append(keyword)
    return present, missing


def parse_document(text: str) -> ParsedDocument:
    text = text or ""
    return ParsedDocument(
        text=text,
        sections=split_sections(text),
        years_experience=extract_years_experience(text),
        education_level=extract_education_level(text),
        word_count=len(tokenize(text)),
    )
