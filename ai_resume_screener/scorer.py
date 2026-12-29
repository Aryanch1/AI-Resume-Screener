"""Weighted, explainable resume-to-job scoring and ranking.

Every point in the final score traces back to a named component, and every
matched skill carries the exact resume line that evidences it. Nothing here
reads names, photos, locations, or any demographic field: the inputs are
resume text and job text, and the output is a gap report a human reviews.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .parser import (
    EDUCATION_LEVELS,
    extract_keywords,
    keyword_coverage,
    parse_document,
    required_education_level,
)
from .rubric import Rubric
from .skills import canonical, extract_skills, skill_evidence


@dataclass
class ComponentScore:
    name: str
    earned: float
    possible: float
    detail: str


@dataclass
class ScoreReport:
    candidate_id: str
    total_score: float
    verdict: str
    components: list[ComponentScore]
    matched_skills: list[str]
    missing_skills: list[str]
    extra_skills: list[str]
    preferred_matched: list[str]
    evidence: dict[str, str]
    keywords_present: list[str]
    keywords_missing: list[str]
    resume_years: float | None
    required_years: float | None
    resume_education: str
    required_education: str
    gaps: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _resolve_skill_list(names: list[str] | None) -> list[str]:
    resolved: list[str] = []
    for name in names or []:
        canon = canonical(name) or name.strip()
        if canon and canon not in resolved:
            resolved.append(canon)
    return resolved


def score_resume(
    resume_text: str,
    jd_text: str,
    rubric: Rubric | None = None,
    candidate_id: str = "candidate",
) -> ScoreReport:
    rubric = rubric or Rubric()
    weights = rubric.normalised_weights()
    resume = parse_document(resume_text)
    jd = parse_document(jd_text)

    resume_skills = extract_skills(resume_text)
    if rubric.required_skills is not None:
        required = _resolve_skill_list(rubric.required_skills)
    else:
        required = extract_skills(jd_text)
    preferred = _resolve_skill_list(rubric.preferred_skills)

    matched = [s for s in required if s in resume_skills]
    missing = [s for s in required if s not in resume_skills]
    extra = [s for s in resume_skills if s not in required and s not in preferred]
    preferred_matched = [s for s in preferred if s in resume_skills]

    components: list[ComponentScore] = []
    gaps: list[str] = []

    # 1. Required skills -------------------------------------------------
    possible = weights["required_skills"]
    if required:
        earned = possible * len(matched) / len(required)
        detail = f"{len(matched)} of {len(required)} required skills found"
    else:
        earned = possible
        detail = "job description names no dictionary skills; full credit"
    components.append(ComponentScore("required_skills", round(earned, 2), round(possible, 2), detail))
    if missing:
        gaps.append("Missing required skills: " + ", ".join(missing))

    # 2. Keyword coverage ------------------------------------------------
    jd_keywords = extract_keywords(jd_text, top_n=30)
    present, missing_kw = keyword_coverage(jd_keywords, resume_text)
    possible = weights["keywords"]
    if jd_keywords:
        earned = possible * len(present) / len(jd_keywords)
        detail = f"{len(present)} of {len(jd_keywords)} top job keywords present"
    else:
        earned = possible
        detail = "no keywords extracted from job description; full credit"
    components.append(ComponentScore("keywords", round(earned, 2), round(possible, 2), detail))

    # 3. Experience ------------------------------------------------------
    possible = weights["experience"]
    required_years = jd.years_experience
    resume_years = resume.years_experience
    if required_years is None:
        earned = possible
        detail = "job description states no minimum years; full credit"
    elif resume_years is None:
        earned = possible * 0.4
        detail = f"job asks {required_years:g} years; resume states no explicit years figure"
        gaps.append(f"Experience unclear: job asks {required_years:g} years, resume gives no years figure")
    elif resume_years >= required_years:
        earned = possible
        detail = f"{resume_years:g} years stated, meets {required_years:g} year requirement"
    else:
        earned = possible * resume_years / required_years
        detail = f"{resume_years:g} years stated, below {required_years:g} year requirement"
        gaps.append(f"Experience gap: {resume_years:g} of {required_years:g} years")
    components.append(ComponentScore("experience", round(earned, 2), round(possible, 2), detail))

    # 4. Education -------------------------------------------------------
    possible = weights["education"]
    req_edu = required_education_level(jd_text)
    res_edu = resume.education_level
    if req_edu == "none":
        earned = possible
        detail = "job description states no education requirement; full credit"
    elif EDUCATION_LEVELS[res_edu] >= EDUCATION_LEVELS[req_edu]:
        earned = possible
        detail = f"{res_edu} meets {req_edu} requirement"
    elif res_edu == "none":
        earned = possible * 0.3
        detail = f"job asks {req_edu}; no education level found on resume"
        gaps.append(f"Education unclear: job asks {req_edu}, none found on resume")
    else:
        earned = possible * EDUCATION_LEVELS[res_edu] / EDUCATION_LEVELS[req_edu]
        detail = f"{res_edu} is below {req_edu} requirement"
        gaps.append(f"Education gap: {res_edu} vs required {req_edu}")
    components.append(ComponentScore("education", round(earned, 2), round(possible, 2), detail))

    total = sum(c.earned for c in components)

    # Preferred-skill bonus, capped, never pushing past 100.
    bonus = 0.0
    if preferred:
        bonus = rubric.preferred_bonus_max * len(preferred_matched) / len(preferred)
        total = min(100.0, total + bonus)
        components.append(ComponentScore(
            "preferred_bonus", round(bonus, 2), round(rubric.preferred_bonus_max, 2),
            f"{len(preferred_matched)} of {len(preferred)} preferred skills found",
        ))

    total = round(total, 2)
    evidence = {}
    for skill in matched:
        snippet = skill_evidence(resume_text, skill)
        if snippet:
            evidence[skill] = snippet

    return ScoreReport(
        candidate_id=candidate_id,
        total_score=total,
        verdict=rubric.verdict(total),
        components=components,
        matched_skills=matched,
        missing_skills=missing,
        extra_skills=extra,
        preferred_matched=preferred_matched,
        evidence=evidence,
        keywords_present=present,
        keywords_missing=missing_kw,
        resume_years=resume_years,
        required_years=required_years,
        resume_education=res_edu,
        required_education=req_edu,
        gaps=gaps,
    )


def rank_resumes(
    resumes: list[tuple[str, str]],
    jd_text: str,
    rubric: Rubric | None = None,
) -> list[ScoreReport]:
    """Score every (candidate_id, resume_text) pair, best first.

    Ties break on matched-skill count, then candidate_id, so ranking is
    fully deterministic for identical inputs.
    """
    reports = [score_resume(text, jd_text, rubric, candidate_id=cid) for cid, text in resumes]
    reports.sort(key=lambda r: (-r.total_score, -len(r.matched_skills), r.candidate_id))
    return reports
