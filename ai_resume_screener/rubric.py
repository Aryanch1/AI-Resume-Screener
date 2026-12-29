"""Screening rubric configuration: component weights and verdict thresholds.

A rubric is plain JSON so a hiring team can version it next to the job post:

    {
      "weights": {"required_skills": 45, "keywords": 25,
                  "experience": 20, "education": 10},
      "thresholds": {"strong": 75, "moderate": 50},
      "required_skills": ["Python", "SQL"],
      "preferred_skills": ["Kubernetes"]
    }

required_skills / preferred_skills are optional overrides. When absent,
required skills are the dictionary skills found in the job description.
Weights are normalised to sum to 100, so relative values are what matter.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

COMPONENTS = ("required_skills", "keywords", "experience", "education")
DEFAULT_WEIGHTS = {"required_skills": 45.0, "keywords": 25.0, "experience": 20.0, "education": 10.0}
DEFAULT_THRESHOLDS = {"strong": 75.0, "moderate": 50.0}


@dataclass
class Rubric:
    weights: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    thresholds: dict[str, float] = field(default_factory=lambda: dict(DEFAULT_THRESHOLDS))
    required_skills: list[str] | None = None
    preferred_skills: list[str] = field(default_factory=list)
    preferred_bonus_max: float = 5.0

    def __post_init__(self) -> None:
        unknown = set(self.weights) - set(COMPONENTS)
        if unknown:
            raise ValueError(f"unknown rubric weight components: {sorted(unknown)}")
        for key, value in self.weights.items():
            if value < 0:
                raise ValueError(f"weight for {key} must not be negative")
        if sum(self.weights.values()) <= 0:
            raise ValueError("rubric weights must sum to more than zero")
        strong = self.thresholds.get("strong", DEFAULT_THRESHOLDS["strong"])
        moderate = self.thresholds.get("moderate", DEFAULT_THRESHOLDS["moderate"])
        if not (0 <= moderate <= strong <= 100):
            raise ValueError("thresholds must satisfy 0 <= moderate <= strong <= 100")
        self.thresholds = {"strong": float(strong), "moderate": float(moderate)}

    def normalised_weights(self) -> dict[str, float]:
        total = sum(self.weights.get(c, 0.0) for c in COMPONENTS)
        return {c: 100.0 * self.weights.get(c, 0.0) / total for c in COMPONENTS}

    def verdict(self, score: float) -> str:
        if score >= self.thresholds["strong"]:
            return "strong match"
        if score >= self.thresholds["moderate"]:
            return "moderate match"
        return "weak match"

    def to_dict(self) -> dict:
        return {
            "weights": dict(self.weights),
            "thresholds": dict(self.thresholds),
            "required_skills": self.required_skills,
            "preferred_skills": list(self.preferred_skills),
            "preferred_bonus_max": self.preferred_bonus_max,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "Rubric":
        if not data:
            return cls()
        if not isinstance(data, dict):
            raise ValueError("rubric must be a JSON object")
        return cls(
            weights={**DEFAULT_WEIGHTS, **(data.get("weights") or {})},
            thresholds={**DEFAULT_THRESHOLDS, **(data.get("thresholds") or {})},
            required_skills=data.get("required_skills"),
            preferred_skills=list(data.get("preferred_skills") or []),
            preferred_bonus_max=float(data.get("preferred_bonus_max", 5.0)),
        )

    @classmethod
    def from_file(cls, path: str | Path) -> "Rubric":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
