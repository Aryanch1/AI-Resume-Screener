"""AI Resume Screener: weighted, explainable resume-to-job matching.

Author: Aryanmouli Cherupalli. MIT License.
"""
from .rubric import Rubric
from .scorer import ScoreReport, rank_resumes, score_resume
from .skills import extract_skills

__version__ = "1.0.0"
__author__ = "Aryanmouli Cherupalli"

__all__ = ["Rubric", "ScoreReport", "extract_skills", "rank_resumes", "score_resume", "__version__"]
