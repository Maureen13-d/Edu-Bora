# Handover

## Project
AI adaptive learning platform for a hackathon (SDG 12). Proposition: one curriculum, multiple learning experiences, better outcomes, less resource waste.

## Current phase
MVP and funder view built and tested (38 tests); hackathon deadline 01:00 EAT on 1 Dec 2026. Remaining work: real AI key test, deployment, demo prep. See docs/IMPLEMENTATION_STATUS.md.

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
tests/test_curriculum.py                   run: python -m pytest tests/
CLAUDE.md                                  rules for any AI assistant working on the repo
```

## Open questions for the team
- Who presents and who drives the live demo.
- Final LLM provider (Gemini free tier recommended).

## Decisions to preserve
- Curriculum JSON is the source of truth; KICD data and team annotations stay in separate files.
- Every generated resource cites sub-strand and outcome ids.
- `content-policy.json` restricted topics are never personalised; students see them only after a teacher approves a neutral version.
- Simulated demo students never create resource events, so SDG 12 reuse figures stay real.
- Do not commit KICD PDFs; cite them instead.

## Exact next tasks
0. Funder view backend: see "Backend to do" in docs/FUNDER_TOOL.md.
1. Get a Gemini key, set `LLM_PROVIDER=gemini` in `.env`, open one lesson and check that it generates. If the model name is rejected, set `GEMINI_MODEL` to a current model listed in AI Studio.
2. Deploy on Render (Blueprint from `render.yaml`) and add the key there.
3. Before the demo: as the teacher, pre-generate and approve the lessons you will show, so a rate limit can't break the demo.
4. After the hackathon: verify Grade 8–9 outcomes against the KICD PDFs, test Kiswahili output, have a teacher review the question bank, move to PostgreSQL.
