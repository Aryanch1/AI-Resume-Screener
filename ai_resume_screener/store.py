"""Optional SQLite persistence for screening runs (standard library only).

Only the score report is stored: candidate_id supplied by the caller, the
score, verdict, matched/missing skills and gaps. Resume text itself is not
persisted, which keeps the stored record minimal.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .scorer import ScoreReport

_SCHEMA = """
CREATE TABLE IF NOT EXISTS screenings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    candidate_id TEXT NOT NULL,
    total_score REAL NOT NULL,
    verdict TEXT NOT NULL,
    matched_skills TEXT NOT NULL,
    missing_skills TEXT NOT NULL,
    gaps TEXT NOT NULL,
    report_json TEXT NOT NULL
);
"""


class ScreeningStore:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(_SCHEMA)
        self._conn.commit()

    def save(self, report: ScoreReport) -> int:
        cursor = self._conn.execute(
            "INSERT INTO screenings (created_at, candidate_id, total_score, verdict,"
            " matched_skills, missing_skills, gaps, report_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                datetime.now(timezone.utc).isoformat(),
                report.candidate_id,
                report.total_score,
                report.verdict,
                json.dumps(report.matched_skills),
                json.dumps(report.missing_skills),
                json.dumps(report.gaps),
                json.dumps(report.to_dict()),
            ),
        )
        self._conn.commit()
        return int(cursor.lastrowid)

    def save_many(self, reports: list[ScoreReport]) -> list[int]:
        return [self.save(r) for r in reports]

    def list_recent(self, limit: int = 50) -> list[dict]:
        rows = self._conn.execute(
            "SELECT id, created_at, candidate_id, total_score, verdict,"
            " matched_skills, missing_skills, gaps FROM screenings"
            " ORDER BY id DESC LIMIT ?",
            (max(1, min(limit, 500)),),
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            for key in ("matched_skills", "missing_skills", "gaps"):
                item[key] = json.loads(item[key])
            result.append(item)
        return result

    def count(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM screenings").fetchone()[0])

    def close(self) -> None:
        self._conn.close()
