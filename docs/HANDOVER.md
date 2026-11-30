# Handover

## Project
AI adaptive learning platform for a hackathon (SDG 12). Proposition: one curriculum, multiple learning experiences, better outcomes, less resource waste.

## Current phase
Phase 1 (investigation and planning) plus the curriculum knowledge base. No application code yet beyond the curriculum loader.

## Agreed so far
- Curriculum: Kenya CBC Junior School, Integrated Science, Grades 7–9.
- Proposed stack: Next.js + FastAPI + PostgreSQL, LLM called only from the backend. Not yet formally confirmed by the team.
- Hackathon datasets (4 CSVs: basic_edu_share, gender_edu_gap, learning_adjusted_years, out_of_school_children) are country-level aggregates. Used for the analytics module only, never for individual learners. No ML model planned unless a justified problem appears.

## Repository
GitHub: https://github.com/Maureen13-d/Edu-Bora (team of two; work on branches, merge via pull requests)
```
curriculum/kenya-cbc/integrated-science/   knowledge base (see docs/CURRICULUM_KNOWLEDGE_BASE.md)
backend/app/curriculum/loader.py           load_kb(), get_kb(), grounding_context()
data-science/datasets/raw/                 the 4 hackathon CSVs, untouched
tests/test_curriculum.py                   run: python -m pytest tests/
CLAUDE.md                                  rules for any AI assistant working on the repo
```

## Open questions for the team
- Hackathon deadline.
- Split of work between the two team members.
- Which LLM API the team has access to (keys/credits).

## Decisions to preserve
- Curriculum JSON is the source of truth; KICD data and team annotations stay in separate files.
- Every generated resource cites sub-strand and outcome ids.
- `content-policy.json` restricted topics are never personalised or freshly generated.
- Do not commit KICD PDFs; cite them instead.

## Exact next tasks
1. Download the three KICD PDFs (URLs in `manifest.json`) and check `grade-8.json` and `grade-9.json` outcomes and Grade 9 assessment indicators against them. Then change `extraction` in the manifest to `verified`.
2. Write `data-science/` cleaning script for the four CSVs (drop aggregates incl. `OWID_*`, flag zero enrolment values, tidy column names) and `docs/DATASET_DOCUMENTATION.md`.
3. Scaffold FastAPI app and PostgreSQL schema; seed `curriculum_units` and `learning_objectives` from the loader.
4. Draft the generation prompt and output schema using `grounding_context()`.
