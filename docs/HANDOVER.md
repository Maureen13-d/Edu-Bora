# Handover

## Project
AI adaptive learning platform for a hackathon (SDG 12). Proposition: one curriculum, multiple learning experiences, better outcomes, less resource waste.

## Current phase
Phase 1 (investigation and planning) plus the curriculum knowledge base. No application code yet beyond the curriculum loader.

The timed **Final plan** sheet is the plan we are executing through the 01:00 submit. It replaces the earlier “no ML model” stance: the afternoon includes a country table, problem types, a pace proxy, and a clustering test that we cite only if it confirms a pattern. HANDOVER’s open questions below are answered there. The Checklist sheet still has TBD owners; do not start those rows until the Owner column is filled.

Partner pass on 30 Nov (branch `feature/partner-review-and-pitch`):

- `docs/PARTNER_REVIEW.md` — bugs and confusing points. There is no app to click through.
- `pitch/index.html` — problem, solution, tech, and close. Open in a browser; arrow keys move.
- `pitch/DEMO_SCRIPT.md` — 3–4 minute path, plus a proposal for who speaks.
- `docs/DEPLOY_RENDER.md` — Render steps for 16:30. The account still has to be created by a person. There is no app to deploy until `feature/mvp` exists.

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
- Hackathon deadline: the Final plan submits at 00:30, with a 30-minute buffer before 01:00. Confirm that is the real deadline.
- Split of work: Owner column on the Final plan. Maureen builds the model, evidence, map, briefs, and lesson tool. Partner owns the review, Render, the pitch, and the backup recording. Shared: who speaks, the demo script, rehearsals, the final test, and submit.
- LLM: Final plan says OpenRouter, `LLM_PROVIDER=openai_compatible`, model `google/gemma-4-31b-it:free`. The key is not in the repo. Maureen creates it.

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
