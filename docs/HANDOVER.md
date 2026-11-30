# Handover

## Project
AI adaptive learning platform for a hackathon (SDG 12). Proposition: one curriculum, multiple learning experiences, better outcomes, less resource waste.

## Current phase
MVP and funder view built and tested (38 tests); hackathon deadline 01:00 EAT on 1 Dec 2026. Remaining work: real AI key test, deployment, demo prep. See docs/IMPLEMENTATION_STATUS.md.

The timed **Final plan** sheet is the plan being executed through the 01:00 submit (partner's point, kept). Owners: Maureen builds and drives the live product; partner owns the review, Render, the pitch and the backup recording; both share the demo script, rehearsals, final test and submit.

Partner deliverables (merged via PR #1, `feature/partner-review-and-pitch`):
- `docs/PARTNER_REVIEW.md`: review written before the app was pushed. See "Response to the partner review" below.
- `pitch/index.html`: deck (open in a browser; arrow keys move). `pitch/DEMO_SCRIPT.md`: 3–4 minute path and speaking roles.
- `docs/DEPLOY_RENDER.md`: Render runbook (variable names now match the code).

## Response to the partner review
1. Plans disagree → resolved: the Final plan is the plan; this file now says so.
2. Nothing to deploy → resolved once the MVP and funder-view commits are merged to `main`.
3. Headlines not reproducible → resolved: `docs/FUNDER_TOOL.md` has a "Headline figures" table with script, table and definition. **"94 of 114" is superseded by 85 of 101**, because it counted pre-2015 data.
4. Kenya 2009 → the brief now states "Out-of-school figures are from 2009" as well as the 2009 enrolment note.
5. Grade 8–9 wording → still unverified; say so if asked.
6. Collaborator access → Maureen to add the partner on GitHub.

**Needs updating in the partner's deck and script (data contradicts them):**
- "94 of 114" → "85 of 101 (70 too slow, 15 going backwards)".
- The "Stay, and don't learn" problem: the data finds **0** such countries among 79. The honest line is "where learning is low, children also leave; the problems come together".
- Clustering *was* tested and confirmed (Moran's I 0.90, p < 0.001), so the hot-spot layer may be shown.
- The sign-ready tool never says which Kenyan Sign Language signs exist (we have no KSL dictionary); every science word is flagged for a Deaf educator. It is expert guidance (card D06), not a proven effect.

## Lessons (format v2)
Lessons are steps with diagrams and quick checks. The 4 demo topics have hand-written lessons (`backend/app/ai/authored_lessons.json`) that a teacher should read and approve. **Reset the database after updating** (`Remove-Item edubora.db; python -m app.seed`), because old lessons are reused from the library.

## Learning companion (built 30 Nov, evening)
A study buddy on every lesson ("Talk it through"), a learner's own view ("What Edu-Bora thinks about me"), and a teacher Insights page. Demo: as Amina, open G7 Mixtures → Talk it through → "I don't get it" → answer the question → see the targeted explanation and "Why this". Then Insights as the teacher. Amina and Brian have demo guardian consent; the teacher is the safeguarding lead. **Reset the database after updating** (new tables). Honest evaluation in docs/EVALUATION.md: say "works end to end; in simulation it does not yet beat simple baselines; a pilot is the real test".

## Run
`pip install -r backend/requirements.txt`, then from `backend/`: `python -m app.seed` and `uvicorn app.main:app --reload`. Demo password: demo1234 (amina, brian, teacher).

## Agreed so far
- Curriculum: Kenya CBC Junior School, Integrated Science, Grades 7–9.
- Stack (changed for the deadline): one FastAPI app serving a plain-JS frontend, SQLite, LLM called only from the backend. See DEVELOPMENT_LOG.
- Hackathon datasets (4 CSVs: basic_edu_share, gender_edu_gap, learning_adjusted_years, out_of_school_children) are country-level aggregates. Used for the analytics module only, never for individual learners. No ML model planned unless a justified problem appears.

## Repository
GitHub: https://github.com/Maureen13-d/Edu-Bora (team of two; work on branches, merge via pull requests)
```
curriculum/kenya-cbc/integrated-science/   knowledge base (see docs/CURRICULUM_KNOWLEDGE_BASE.md)
backend/app/curriculum/loader.py           load_kb(), get_kb(), grounding_context()
data-science/datasets/raw/                 the 4 hackathon CSVs, untouched
backend/app/                               FastAPI app, learning loop, AI providers (see README)
backend/static/                            web frontend incl. funder view (funder.js)
data-science/src/                          pipeline.py, funder_models.py, map/
evidence/evidence_cards.json               evidence library for country briefs
pitch/                                     partner's deck and demo script
tests/                                     run: python -m pytest tests/
CLAUDE.md                                  rules for any AI assistant working on the repo
```

## Open questions for the team
- Confirm 00:30 submit / 01:00 deadline (Final plan).
- Who speaks: the partner's proposal is in `pitch/DEMO_SCRIPT.md`; confirm before the 21:45 rehearsal.

## Decisions to preserve
- Curriculum JSON is the source of truth; KICD data and team annotations stay in separate files.
- Every generated resource cites sub-strand and outcome ids.
- `content-policy.json` restricted topics are never personalised; students see them only after a teacher approves a neutral version.
- Simulated demo students never create resource events, so SDG 12 reuse figures stay real.
- Do not commit KICD PDFs; cite them instead.

## Exact next tasks
0. Funder AI layer is built (AI summaries + Ask the evidence). The sign-ready tool for deaf learners is built too (demo: Library → G8 Transformation of Energy → Make sign-ready version → Approve → as Amina, "Simple words + pictures"). Before the demo, open the briefs you will show and click "Write the summary" once with the key set, so they are cached.
1. Merge the app and funder view into `main` (main is still the initial commit).
2. LLM is OpenRouter: in `.env` set `LLM_PROVIDER=openai_compatible`, `OPENAI_COMPAT_API_KEY`, `OPENAI_COMPAT_MODEL=google/gemma-4-31b-it:free`. Open one lesson and check that it generates.
3. Deploy on Render (Blueprint from `render.yaml`, per `docs/DEPLOY_RENDER.md`) and add the key there.
4. Before the demo: as the teacher, pre-generate and approve the lessons you will show, so a rate limit can't break the demo.
5. After the hackathon: verify Grade 8–9 outcomes against the KICD PDFs, test Kiswahili output, have a teacher review the question bank, move to PostgreSQL.
