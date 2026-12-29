# AI Resume Screener

Weighted, explainable resume screening against a job description: skill
extraction from a curated dictionary, n-gram keyword coverage, experience
and education checks, an honest gap report with evidence lines, ranking of
many resumes against one role, a CLI, a REST API, and a web dashboard.

Built with the Python standard library only. Zero dependencies, no API
keys, no network calls. Everything runs locally and deterministically, so
the same inputs always produce the same score.

## Why this exists

Screening tools often return a single opaque number. This one shows its
work: every point traces to a named component, every matched skill carries
the exact resume line that evidences it, and every gap is listed plainly
so a human can judge. It is a first-pass triage aid, not a hiring decision.

## Fairness note

No demographic fields are read or used anywhere in this project. The inputs
are resume text and job text; the score is computed only from skills,
keywords, stated years of experience, and education level. Names, photos,
locations, and personal details play no part in scoring. A human should
always review the gap report before acting on a ranking, and teams should
audit outcomes for bias in their own process, because keyword matching can
only reward what a resume happens to spell out.

## Features

- **Skill extraction** — curated dictionary of 80+ technology skills with
  aliases (`postgres` → PostgreSQL, `k8s` → Kubernetes, `nodejs` → Node.js),
  word-boundary matching so `JavaScript` never counts as Java, and special
  names handled correctly (C++, C#, CI/CD, Next.js).
- **Keyword extraction** — top unigrams and bigrams from the job
  description with stopwords removed, then coverage checked on the resume.
- **Weighted scoring** — required skills 45, keyword coverage 25,
  experience 20, education 10 by default, plus a capped preferred-skill
  bonus. All weights and verdict thresholds are configurable per rubric.
- **Gap report** — matched skills, missing skills, extra skills, evidence
  snippets, and plain-language gaps (missing skills, experience shortfall,
  education mismatch, unclear figures).
- **Ranking** — many resumes against one job description, deterministic
  tie-breaking, best first.
- **Rubric config** — JSON file for weights, thresholds, required-skill
  overrides, and preferred skills.
- **CLI** — `score`, `explain`, `rank`, `demo`, `serve`, with `--json`,
  `--format csv`, `--rubric`, `--out`, and optional `--db` storage.
- **REST API + dashboard** — standard library `http.server`, single-page
  dashboard with no external assets.
- **Export** — CSV and JSON for rankings, from the CLI or the API.
- **Optional SQLite storage** — screenings can be persisted; resume text
  itself is never stored, only the score report.
- **Demo seed data** — three fictional candidates, clearly labelled demo,
  ranked against a sample AI Engineer role.

## Architecture

```
ai_resume_screener/
  skills.py     curated skill dictionary, alias resolution, evidence lines
  parser.py     sections, years of experience, education, keyword n-grams
  rubric.py     weights, thresholds, required/preferred skill config (JSON)
  scorer.py     weighted component scoring, gap report, ranking
  exporter.py   CSV and JSON export
  store.py      optional SQLite persistence of score reports
  demo_data.py  fictional demo job description and candidates
  server.py     REST API and dashboard (http.server)
  cli.py        score / explain / rank / demo / serve commands
tests/          68 unittest tests across skills, parser, scorer, rubric,
                exporter, store, CLI, and the live HTTP server
examples/       sample job description, two demo resumes, sample rubric
```

Scoring flow: parse both documents → extract required skills from the job
description (or the rubric override) → score each component against its
normalised weight → add any capped preferred bonus → verdict from the
rubric thresholds → gap report with evidence.

## How to run

Requires Python 3.10 or newer. Nothing to install.

```bash
# Rank the fictional demo candidates
python -m ai_resume_screener demo

# Score one resume, with evidence lines and keyword detail
python -m ai_resume_screener explain \
  --resume examples/resume-demo-a.txt \
  --jd examples/job-description.txt \
  --rubric examples/rubric.json

# Rank several resumes and export CSV
python -m ai_resume_screener rank \
  --jd examples/job-description.txt \
  --resumes examples/resume-demo-a.txt examples/resume-demo-b.txt \
  --format csv --out ranking.csv

# REST API and dashboard at http://127.0.0.1:8000
python -m ai_resume_screener serve --port 8000 --db screenings.db

# Tests
python -m unittest discover -s tests -v
```

## REST API

| Method | Path | Body / notes |
|---|---|---|
| GET | `/` | dashboard |
| GET | `/api/health` | `{"status": "ok", ...}` |
| GET | `/api/demo` | demo job description and fictional resumes |
| GET | `/api/rankings` | demo ranking; `?source=store` for stored screenings |
| POST | `/api/score` | `{"jd_text", "resume_text", "candidate_id"?, "rubric"?}` |
| POST | `/api/rank` | `{"jd_text", "resumes": [{"candidate_id", "text"}], "rubric"?}` |
| POST | `/api/export` | same as rank plus `"format": "csv"` or `"json"` |

## Rubric format

```json
{
  "weights": {"required_skills": 50, "keywords": 20, "experience": 20, "education": 10},
  "thresholds": {"strong": 75, "moderate": 50},
  "required_skills": ["Python", "SQL"],
  "preferred_skills": ["Kubernetes", "Pinecone"],
  "preferred_bonus_max": 5
}
```

`required_skills` is optional; without it, required skills come from the
job description. Weights are normalised, so only their ratios matter.

## Real output

Demo ranking, from an actual run:

```
$ python -m ai_resume_screener demo
Demo ranking (all candidates are fictional)

#   Candidate               Score    Verdict           Missing skills
1   demo-candidate-a        87.5     strong match      none
2   demo-candidate-b        41.67    weak match        SQL, FastAPI, Redis, AWS, Kubernetes, CI/CD, Machine Learning, LLM, RAG, LangChain, Pinecone, Unit Testing
3   demo-candidate-c        22.5     weak match        Python, TypeScript, React, FastAPI, REST API, Redis, PostgreSQL, AWS, Docker, Kubernetes, CI/CD, Machine Learning, LLM, RAG, LangChain, Pinecone, Unit Testing
```

Explain mode, from an actual run:

```
$ python -m ai_resume_screener explain --resume examples/resume-demo-a.txt \
    --jd examples/job-description.txt --rubric examples/rubric.json
Candidate: resume-demo-a
Score: 95.0 / 100  (strong match)

Components:
  required_skills    50.0 / 50.0   18 of 18 required skills found
  keywords           10.0 / 20.0   15 of 30 top job keywords present
  experience         20.0 / 20.0   5 years stated, meets 4 year requirement
  education          10.0 / 10.0   bachelor meets bachelor requirement
  preferred_bonus     5.0 / 5.0    2 of 2 preferred skills found

Matched skills (18): Python, TypeScript, SQL, React, FastAPI, REST API, Redis, PostgreSQL, AWS, Docker, Kubernetes, CI/CD, Machine Learning, LLM, RAG, LangChain, Pinecone, Unit Testing
Missing skills (0): none
Preferred matched: Kubernetes, Pinecone
Extra skills on resume: GitHub Actions, PyTorch
```

Test suite, from an actual run:

```
$ python -m unittest discover -s tests
....................................................................
----------------------------------------------------------------------
Ran 68 tests in 0.894s

OK
```

Live server smoke test, from an actual run:

```
GET  /                            200 text/html; charset=utf-8
GET  /api/health                  {"status": "ok", "service": "ai-resume-screener", "version": "1.0.0"}
GET  /api/rankings                demo-candidate-a 87.5 strong match / demo-candidate-b 41.67 / demo-candidate-c 22.5
POST /api/score                   demo-candidate-a 87.5 strong match, missing: []
POST /api/export (csv)            rank,candidate_id,total_score,... 1,demo-candidate-a,87.5,...
GET  /api/rankings?source=store   [('demo-candidate-a', 87.5)]
GET  /api/nope                    404
```

## Design decisions

- **Deterministic over clever.** Dictionary matching and frequency keywords
  are less glamorous than embeddings, but every score can be explained line
  by line, which matters when a person is on the other side of the ranking.
- **Honest about unknowns.** A resume with no explicit years figure gets
  partial experience credit and a flagged gap, not a silent zero or a guess
  from date ranges. A job description that states no requirement gives full
  credit for that component instead of punishing the candidate.
- **Standard library only.** The whole project runs anywhere Python runs,
  with no install step and no supply chain to audit.

## License

MIT License. Copyright (c) 2026 Aryanmouli Cherupalli. See [LICENSE](LICENSE).
