"""Command line interface.

  python -m ai_resume_screener score   --resume resume.txt --jd job.txt
  python -m ai_resume_screener explain --resume resume.txt --jd job.txt
  python -m ai_resume_screener rank    --jd job.txt --resumes a.txt b.txt
  python -m ai_resume_screener demo
  python -m ai_resume_screener serve   --port 8000 [--db screenings.db]

Add --json for machine-readable output, --format csv on rank/export,
--rubric rubric.json for custom weights/thresholds, and --out FILE to
write the result to a file instead of stdout.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .demo_data import DEMO_JOB_DESCRIPTION, DEMO_RESUMES
from .exporter import report_to_json, reports_to_csv, reports_to_json
from .rubric import Rubric
from .scorer import ScoreReport, rank_resumes, score_resume
from .server import serve
from .store import ScreeningStore


def format_report(report: ScoreReport, explain: bool = False) -> str:
    lines = [
        f"Candidate: {report.candidate_id}",
        f"Score: {report.total_score} / 100  ({report.verdict})",
        "",
        "Components:",
    ]
    for component in report.components:
        lines.append(
            f"  {component.name:<16} {component.earned:>6} / {component.possible:<6} {component.detail}"
        )
    lines += [
        "",
        f"Matched skills ({len(report.matched_skills)}): "
        + (", ".join(report.matched_skills) or "none"),
        f"Missing skills ({len(report.missing_skills)}): "
        + (", ".join(report.missing_skills) or "none"),
    ]
    if report.preferred_matched:
        lines.append("Preferred matched: " + ", ".join(report.preferred_matched))
    if report.extra_skills:
        lines.append("Extra skills on resume: " + ", ".join(report.extra_skills))
    lines.append(
        f"Experience: resume {report.resume_years} years, job requires {report.required_years}"
    )
    lines.append(
        f"Education: resume {report.resume_education}, job requires {report.required_education}"
    )
    if report.gaps:
        lines.append("")
        lines.append("Gaps:")
        lines += [f"  - {gap}" for gap in report.gaps]
    if explain:
        if report.evidence:
            lines.append("")
            lines.append("Evidence (exact resume lines):")
            for skill, snippet in report.evidence.items():
                lines.append(f"  {skill}: {snippet}")
        lines.append("")
        lines.append("Keywords present: " + (", ".join(report.keywords_present) or "none"))
        lines.append("Keywords missing: " + (", ".join(report.keywords_missing) or "none"))
    return "\n".join(lines)


def format_ranking(reports: list[ScoreReport]) -> str:
    lines = [f"{'#':<4}{'Candidate':<24}{'Score':<9}{'Verdict':<18}Missing skills"]
    for rank, report in enumerate(reports, start=1):
        lines.append(
            f"{rank:<4}{report.candidate_id:<24}{report.total_score:<9}"
            f"{report.verdict:<18}{', '.join(report.missing_skills) or 'none'}"
        )
    return "\n".join(lines)


def _read(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _emit(text: str, out: str | None) -> None:
    if out:
        Path(out).write_text(text + "\n", encoding="utf-8")
        print(f"Wrote {out}")
    else:
        print(text)


def _rubric(args: argparse.Namespace) -> Rubric:
    return Rubric.from_file(args.rubric) if getattr(args, "rubric", None) else Rubric()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-resume-screener",
        description="Weighted, explainable resume screening against a job description.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    for name, help_text in (("score", "score one resume"),
                            ("explain", "score one resume with evidence and keywords")):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("--resume", required=True, help="path to resume text file")
        cmd.add_argument("--jd", required=True, help="path to job description text file")
        cmd.add_argument("--candidate-id", default=None)
        cmd.add_argument("--rubric", default=None, help="path to rubric JSON")
        cmd.add_argument("--json", action="store_true")
        cmd.add_argument("--out", default=None)
        cmd.add_argument("--db", default=None, help="optional SQLite file to store the screening")

    rank = sub.add_parser("rank", help="rank several resumes against one job description")
    rank.add_argument("--jd", required=True)
    rank.add_argument("--resumes", nargs="+", required=True, help="resume text files")
    rank.add_argument("--rubric", default=None)
    rank.add_argument("--format", choices=("table", "json", "csv"), default="table")
    rank.add_argument("--out", default=None)
    rank.add_argument("--db", default=None)

    demo = sub.add_parser("demo", help="rank the fictional demo candidates")
    demo.add_argument("--format", choices=("table", "json", "csv"), default="table")
    demo.add_argument("--out", default=None)

    serve_cmd = sub.add_parser("serve", help="run the REST API and dashboard")
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)
    serve_cmd.add_argument("--db", default=None, help="optional SQLite file for stored screenings")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command in ("score", "explain"):
            candidate_id = args.candidate_id or Path(args.resume).stem
            report = score_resume(_read(args.resume), _read(args.jd), _rubric(args),
                                   candidate_id=candidate_id)
            if args.db:
                store = ScreeningStore(args.db)
                store.save(report)
                store.close()
            text = report_to_json(report) if args.json else format_report(
                report, explain=args.command == "explain")
            _emit(text, args.out)
        elif args.command == "rank":
            resumes = [(Path(p).stem, _read(p)) for p in args.resumes]
            reports = rank_resumes(resumes, _read(args.jd), _rubric(args))
            if args.db:
                store = ScreeningStore(args.db)
                store.save_many(reports)
                store.close()
            text = {"table": format_ranking, "json": reports_to_json,
                    "csv": reports_to_csv}[args.format](reports)
            _emit(text, args.out)
        elif args.command == "demo":
            reports = rank_resumes(DEMO_RESUMES, DEMO_JOB_DESCRIPTION)
            header = "Demo ranking (all candidates are fictional)\n\n"
            text = {"table": lambda r: header + format_ranking(r),
                    "json": reports_to_json, "csv": reports_to_csv}[args.format](reports)
            _emit(text, args.out)
        elif args.command == "serve":
            serve(host=args.host, port=args.port, db_path=args.db)
    except FileNotFoundError as exc:
        print(f"error: file not found: {exc.filename}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
