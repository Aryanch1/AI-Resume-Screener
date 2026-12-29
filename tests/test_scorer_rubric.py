import json
import tempfile
import unittest
from pathlib import Path

from ai_resume_screener.demo_data import DEMO_JOB_DESCRIPTION, DEMO_RESUMES
from ai_resume_screener.rubric import Rubric
from ai_resume_screener.scorer import rank_resumes, score_resume

JD = (
    "AI Engineer. Python, FastAPI, PostgreSQL, Docker. "
    "4+ years of experience. Bachelor's degree required."
)
STRONG_RESUME = (
    "Engineer with 5 years. Python and FastAPI services, PostgreSQL, Docker. "
    "Bachelor's degree in Computer Science."
)
WEAK_RESUME = "Recent graduate. HTML and CSS. Bachelor's degree."


class ScorerTests(unittest.TestCase):
    def test_strong_resume_scores_high(self):
        report = score_resume(STRONG_RESUME, JD)
        self.assertGreaterEqual(report.total_score, 75)
        self.assertEqual(report.verdict, "strong match")
        self.assertEqual(report.missing_skills, [])

    def test_weak_resume_scores_low_with_gaps(self):
        report = score_resume(WEAK_RESUME, JD)
        self.assertLess(report.total_score, 50)
        self.assertIn("Python", report.missing_skills)
        self.assertTrue(report.gaps)

    def test_components_sum_to_total_without_bonus(self):
        report = score_resume(STRONG_RESUME, JD)
        self.assertAlmostEqual(
            sum(c.earned for c in report.components), report.total_score, places=2
        )

    def test_score_bounds(self):
        for resume in (STRONG_RESUME, WEAK_RESUME, "", "Python " * 50):
            report = score_resume(resume, JD)
            self.assertGreaterEqual(report.total_score, 0)
            self.assertLessEqual(report.total_score, 100)

    def test_evidence_for_matched_skills(self):
        report = score_resume(STRONG_RESUME, JD)
        self.assertIn("Python", report.evidence)
        self.assertIn("Python", report.evidence["Python"])

    def test_extra_skills_reported(self):
        report = score_resume(STRONG_RESUME + " Also Kubernetes and Redis.", JD)
        self.assertIn("Kubernetes", report.extra_skills)
        self.assertIn("Redis", report.extra_skills)

    def test_experience_partial_credit(self):
        report = score_resume(
            "2 years. Python FastAPI PostgreSQL Docker. Bachelor's degree.", JD
        )
        experience = next(c for c in report.components if c.name == "experience")
        self.assertAlmostEqual(experience.earned, experience.possible / 2, places=2)

    def test_experience_missing_figure_gap(self):
        report = score_resume("Python FastAPI PostgreSQL Docker. Bachelor's degree.", JD)
        self.assertTrue(any("Experience unclear" in g for g in report.gaps))

    def test_education_below_requirement(self):
        jd = "Python role. Master's degree required."
        report = score_resume("Python dev. Bachelor's degree.", jd)
        self.assertTrue(any("Education gap" in g for g in report.gaps))

    def test_no_requirements_full_credit_components(self):
        report = score_resume("Python dev.", "Friendly team, interesting problems.")
        for component in report.components:
            if component.name in ("experience", "education", "required_skills"):
                self.assertEqual(component.earned, component.possible)

    def test_preferred_bonus_capped_at_100(self):
        rubric = Rubric(preferred_skills=["Docker"], preferred_bonus_max=5)
        report = score_resume(STRONG_RESUME, JD, rubric)
        self.assertLessEqual(report.total_score, 100)
        self.assertEqual(report.preferred_matched, ["Docker"])

    def test_required_skills_override(self):
        rubric = Rubric(required_skills=["Python", "Kubernetes"])
        report = score_resume(STRONG_RESUME, JD, rubric)
        self.assertEqual(report.matched_skills, ["Python"])
        self.assertEqual(report.missing_skills, ["Kubernetes"])

    def test_report_serialisable(self):
        payload = json.dumps(score_resume(STRONG_RESUME, JD).to_dict())
        self.assertIn("total_score", payload)


class RankingTests(unittest.TestCase):
    def test_demo_ranking_order(self):
        ranking = rank_resumes(DEMO_RESUMES, DEMO_JOB_DESCRIPTION)
        self.assertEqual(
            [r.candidate_id for r in ranking],
            ["demo-candidate-a", "demo-candidate-b", "demo-candidate-c"],
        )
        scores = [r.total_score for r in ranking]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_ranking_deterministic_on_ties(self):
        resumes = [("b-candidate", STRONG_RESUME), ("a-candidate", STRONG_RESUME)]
        ranking = rank_resumes(resumes, JD)
        self.assertEqual([r.candidate_id for r in ranking], ["a-candidate", "b-candidate"])

    def test_ranking_empty(self):
        self.assertEqual(rank_resumes([], JD), [])


class RubricTests(unittest.TestCase):
    def test_weights_normalise_to_100(self):
        rubric = Rubric(weights={"required_skills": 2, "keywords": 1,
                                 "experience": 1, "education": 0})
        normalised = rubric.normalised_weights()
        self.assertAlmostEqual(sum(normalised.values()), 100.0)
        self.assertAlmostEqual(normalised["required_skills"], 50.0)

    def test_verdict_thresholds(self):
        rubric = Rubric()
        self.assertEqual(rubric.verdict(90), "strong match")
        self.assertEqual(rubric.verdict(60), "moderate match")
        self.assertEqual(rubric.verdict(10), "weak match")

    def test_invalid_weight_component_rejected(self):
        with self.assertRaises(ValueError):
            Rubric(weights={"charisma": 10})

    def test_negative_weight_rejected(self):
        with self.assertRaises(ValueError):
            Rubric(weights={"required_skills": -1})

    def test_invalid_thresholds_rejected(self):
        with self.assertRaises(ValueError):
            Rubric(thresholds={"strong": 40, "moderate": 60})

    def test_from_dict_and_file(self):
        rubric = Rubric.from_dict({"weights": {"required_skills": 60},
                                   "preferred_skills": ["Docker"]})
        self.assertEqual(rubric.weights["required_skills"], 60)
        self.assertEqual(rubric.preferred_skills, ["Docker"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rubric.json"
            path.write_text(json.dumps(rubric.to_dict()), encoding="utf-8")
            loaded = Rubric.from_file(path)
        self.assertEqual(loaded.weights, rubric.weights)

    def test_from_dict_none_is_default(self):
        self.assertEqual(Rubric.from_dict(None).weights, Rubric().weights)


if __name__ == "__main__":
    unittest.main()
