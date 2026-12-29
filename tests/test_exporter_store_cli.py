import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from ai_resume_screener.cli import format_ranking, format_report, main
from ai_resume_screener.demo_data import DEMO_JOB_DESCRIPTION, DEMO_RESUMES
from ai_resume_screener.exporter import reports_to_csv, reports_to_json
from ai_resume_screener.scorer import rank_resumes, score_resume
from ai_resume_screener.store import ScreeningStore


class ExporterTests(unittest.TestCase):
    def setUp(self):
        self.reports = rank_resumes(DEMO_RESUMES, DEMO_JOB_DESCRIPTION)

    def test_json_export_round_trip(self):
        data = json.loads(reports_to_json(self.reports))
        self.assertEqual(len(data), 3)
        self.assertEqual(data[0]["candidate_id"], "demo-candidate-a")

    def test_csv_export_header_and_rows(self):
        rows = list(csv.DictReader(io.StringIO(reports_to_csv(self.reports))))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["rank"], "1")
        self.assertEqual(rows[0]["candidate_id"], "demo-candidate-a")
        self.assertIn("Python", rows[0]["matched_skills"])

    def test_csv_export_empty(self):
        rows = list(csv.DictReader(io.StringIO(reports_to_csv([]))))
        self.assertEqual(rows, [])


class StoreTests(unittest.TestCase):
    def test_save_and_list(self):
        store = ScreeningStore()
        report = score_resume(DEMO_RESUMES[0][1], DEMO_JOB_DESCRIPTION,
                              candidate_id="demo-candidate-a")
        row_id = store.save(report)
        self.assertGreater(row_id, 0)
        self.assertEqual(store.count(), 1)
        recent = store.list_recent()
        self.assertEqual(recent[0]["candidate_id"], "demo-candidate-a")
        self.assertIn("Python", recent[0]["matched_skills"])
        store.close()

    def test_save_many_and_file_backed(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "screenings.db"
            store = ScreeningStore(db)
            ids = store.save_many(rank_resumes(DEMO_RESUMES, DEMO_JOB_DESCRIPTION))
            self.assertEqual(len(ids), 3)
            store.close()
            reopened = ScreeningStore(db)
            self.assertEqual(reopened.count(), 3)
            reopened.close()


class CliTests(unittest.TestCase):
    def run_cli(self, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(argv)
        return code, stdout.getvalue(), stderr.getvalue()

    def test_demo_command(self):
        code, out, _ = self.run_cli(["demo"])
        self.assertEqual(code, 0)
        self.assertIn("fictional", out)
        self.assertIn("demo-candidate-a", out)

    def test_demo_csv_command(self):
        code, out, _ = self.run_cli(["demo", "--format", "csv"])
        self.assertEqual(code, 0)
        self.assertIn("candidate_id", out.splitlines()[0])

    def test_score_and_explain_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            resume = Path(tmp) / "resume.txt"
            jd = Path(tmp) / "jd.txt"
            resume.write_text(DEMO_RESUMES[0][1], encoding="utf-8")
            jd.write_text(DEMO_JOB_DESCRIPTION, encoding="utf-8")
            code, out, _ = self.run_cli(
                ["score", "--resume", str(resume), "--jd", str(jd)])
            self.assertEqual(code, 0)
            self.assertIn("Score:", out)
            code, out, _ = self.run_cli(
                ["explain", "--resume", str(resume), "--jd", str(jd), "--json"])
            self.assertEqual(code, 0)
            self.assertIn("evidence", json.loads(out))

    def test_rank_command_writes_out_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            jd = Path(tmp) / "jd.txt"
            jd.write_text(DEMO_JOB_DESCRIPTION, encoding="utf-8")
            paths = []
            for candidate_id, text in DEMO_RESUMES:
                path = Path(tmp) / f"{candidate_id}.txt"
                path.write_text(text, encoding="utf-8")
                paths.append(str(path))
            out_file = Path(tmp) / "ranking.csv"
            code, out, _ = self.run_cli(
                ["rank", "--jd", str(jd), "--resumes", *paths,
                 "--format", "csv", "--out", str(out_file)])
            self.assertEqual(code, 0)
            self.assertTrue(out_file.exists())
            self.assertIn("demo-candidate-a", out_file.read_text(encoding="utf-8"))

    def test_missing_file_returns_error_code(self):
        code, _out, err = self.run_cli(
            ["score", "--resume", "nope.txt", "--jd", "also-nope.txt"])
        self.assertEqual(code, 2)
        self.assertIn("file not found", err)

    def test_format_helpers(self):
        reports = rank_resumes(DEMO_RESUMES, DEMO_JOB_DESCRIPTION)
        self.assertIn("demo-candidate-a", format_ranking(reports))
        explained = format_report(reports[0], explain=True)
        self.assertIn("Evidence", explained)
        self.assertIn("Keywords present", explained)


if __name__ == "__main__":
    unittest.main()
