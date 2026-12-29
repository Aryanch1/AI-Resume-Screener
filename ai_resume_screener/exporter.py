"""CSV and JSON export for score reports and rankings."""
from __future__ import annotations

import csv
import io
import json

from .scorer import ScoreReport

CSV_FIELDS = [
    "rank", "candidate_id", "total_score", "verdict",
    "matched_skills", "missing_skills", "preferred_matched",
    "resume_years", "required_years", "resume_education",
    "required_education", "gaps",
]


def reports_to_json(reports: list[ScoreReport], indent: int = 2) -> str:
    return json.dumps([r.to_dict() for r in reports], indent=indent)


def report_to_json(report: ScoreReport, indent: int = 2) -> str:
    return json.dumps(report.to_dict(), indent=indent)


def reports_to_csv(reports: list[ScoreReport]) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS)
    writer.writeheader()
    for rank, report in enumerate(reports, start=1):
        writer.writerow({
            "rank": rank,
            "candidate_id": report.candidate_id,
            "total_score": report.total_score,
            "verdict": report.verdict,
            "matched_skills": "; ".join(report.matched_skills),
            "missing_skills": "; ".join(report.missing_skills),
            "preferred_matched": "; ".join(report.preferred_matched),
            "resume_years": "" if report.resume_years is None else report.resume_years,
            "required_years": "" if report.required_years is None else report.required_years,
            "resume_education": report.resume_education,
            "required_education": report.required_education,
            "gaps": " | ".join(report.gaps),
        })
    return buffer.getvalue()
