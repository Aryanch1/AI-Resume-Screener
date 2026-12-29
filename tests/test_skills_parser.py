import unittest

from ai_resume_screener.parser import (
    extract_education_level,
    extract_keywords,
    extract_years_experience,
    keyword_coverage,
    parse_document,
    required_education_level,
    split_sections,
)
from ai_resume_screener.skills import canonical, category_of, extract_skills, skill_evidence


class SkillExtractionTests(unittest.TestCase):
    def test_extracts_named_skills(self):
        self.assertEqual(
            extract_skills("Python and React with PostgreSQL"),
            ["Python", "React", "PostgreSQL"],
        )

    def test_aliases_resolve_to_canonical(self):
        self.assertIn("PostgreSQL", extract_skills("deep postgres tuning"))
        self.assertIn("Kubernetes", extract_skills("ran k8s clusters"))
        self.assertIn("Node.js", extract_skills("nodejs services"))

    def test_case_insensitive(self):
        self.assertIn("Python", extract_skills("PYTHON everywhere"))

    def test_no_partial_word_matches(self):
        # "JavaScript" must not also count as Java; "reaction" is not React.
        skills = extract_skills("JavaScript reaction times")
        self.assertIn("JavaScript", skills)
        self.assertNotIn("Java", skills)
        self.assertNotIn("React", skills)

    def test_special_character_skills(self):
        skills = extract_skills("C++ and C# with Node.js and CI/CD")
        for expected in ("C++", "C#", "Node.js", "CI/CD"):
            self.assertIn(expected, skills)

    def test_empty_text(self):
        self.assertEqual(extract_skills(""), [])
        self.assertEqual(extract_skills("no tech mentioned here at all"), [])

    def test_canonical_lookup(self):
        self.assertEqual(canonical("postgres"), "PostgreSQL")
        self.assertEqual(canonical("Python"), "Python")
        self.assertIsNone(canonical("COBOL"))

    def test_category_lookup(self):
        self.assertEqual(category_of("Python"), "language")
        self.assertEqual(category_of("k8s"), "devops")
        self.assertIsNone(category_of("COBOL"))

    def test_evidence_snippet(self):
        text = "Intro line.\nBuilt RAG pipelines with LangChain for search.\nOther."
        self.assertEqual(
            skill_evidence(text, "LangChain"),
            "Built RAG pipelines with LangChain for search.",
        )

    def test_evidence_missing_skill(self):
        self.assertIsNone(skill_evidence("Python only", "Kubernetes"))


class ParserTests(unittest.TestCase):
    def test_years_plain(self):
        self.assertEqual(extract_years_experience("5 years of experience"), 5.0)

    def test_years_plus(self):
        self.assertEqual(extract_years_experience("requires 4+ years"), 4.0)

    def test_years_range_takes_lower_bound(self):
        self.assertEqual(extract_years_experience("3 to 5 years in the role"), 3.0)

    def test_years_word_number(self):
        self.assertEqual(extract_years_experience("five years building APIs"), 5.0)

    def test_years_absent(self):
        self.assertIsNone(extract_years_experience("seasoned engineer"))
        self.assertIsNone(extract_years_experience(""))

    def test_education_levels(self):
        self.assertEqual(extract_education_level("PhD in Computer Science"), "phd")
        self.assertEqual(extract_education_level("Master's degree"), "master")
        self.assertEqual(extract_education_level("Bachelor's degree"), "bachelor")
        self.assertEqual(extract_education_level("no schooling mentioned"), "none")

    def test_education_highest_wins_on_resume(self):
        self.assertEqual(
            extract_education_level("Bachelor's degree, later a Master's degree"),
            "master",
        )

    def test_required_education_lowest_suffices(self):
        jd = "Requirements\nBachelor's degree or Master's degree in Computer Science."
        self.assertEqual(required_education_level(jd), "bachelor")

    def test_split_sections(self):
        text = "Jane Example\nSummary\nBuilder.\nExperience\nDid things.\nEducation\nBachelor's degree"
        sections = split_sections(text)
        self.assertIn("summary", sections)
        self.assertIn("experience", sections)
        self.assertIn("education", sections)
        self.assertIn("Jane Example", sections["header"])

    def test_keywords_ranked_and_stopwords_removed(self):
        keywords = extract_keywords("python python python docker the and of", top_n=5)
        self.assertEqual(keywords[0], ("python", 3))
        self.assertNotIn("the", [k for k, _ in keywords])

    def test_keyword_bigrams_present(self):
        keywords = dict(extract_keywords("machine learning machine learning", top_n=10))
        self.assertEqual(keywords.get("machine learning"), 2)

    def test_keyword_coverage_split(self):
        present, missing = keyword_coverage(
            [("python", 3), ("kubernetes", 2)], "I write Python daily"
        )
        self.assertEqual(present, ["python"])
        self.assertEqual(missing, ["kubernetes"])

    def test_parse_document(self):
        doc = parse_document("Summary\nEngineer with 6 years.\nEducation\nMaster's degree")
        self.assertEqual(doc.years_experience, 6.0)
        self.assertEqual(doc.education_level, "master")
        self.assertGreater(doc.word_count, 0)


if __name__ == "__main__":
    unittest.main()
