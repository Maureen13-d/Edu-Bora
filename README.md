# Edu-Bora

AI-powered adaptive learning for Kenya's CBC Junior School (Grades 7–9), starting with Integrated Science.

**One curriculum. Multiple learning experiences. Better learning outcomes. Less resource waste.** (SDG 12)

## What it does
- **Personalised lessons.** Each lesson pack (explanation, real-world example, key points, flashcards and quiz) is written for the learner's interest, level and language. Every pack is grounded in the official KICD learning outcomes and cites them by id.
- **Adaptive loop.** Check-in quiz → lesson → quiz → mastery per learning outcome → explainable next-step recommendation. Weak foundations send the learner to the prerequisite topic. Mastery uses the CBC rubric bands (Exceeds / Meets / Approaches / Below expectations).
- **Reuse before generate (SDG 12).** A lesson pack is created once per topic, interest, level and language, then reused by every matching learner. The teacher dashboard reports lessons served, the reuse rate and AI generations avoided, all from real usage.
- **Teachers in control.** An approval queue shows automatic safety and scope checks. Edits are saved as new versions. Topics can be assigned. Learners who need support are flagged. Sensitive topics (reproduction, STIs) are never personalised and only reach students once a teacher approves them.
- **Funder view (public, `/#funders`).** A map and one-page country briefs: where children are lost, how fast each country is moving towards 2030, which countries cluster, and an evidence-backed package (including deaf learners) for each. Methods are in `docs/FUNDER_TOOL.md`.
- **Education data.** Three analyses of the hackathon datasets (out-of-school children, learning-adjusted years of school, gender parity), with limitations shown.

## Run it locally (Windows PowerShell)
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend
python -m app.seed
uvicorn app.main:app --reload
```
Open http://localhost:8000. Demo accounts (password `demo1234`): `amina` and `brian` (students), `teacher`.
On macOS or Linux, activate with `source .venv/bin/activate`.

## Turn on real AI
Copy `.env.example` to `.env` in the repo root and set, for example:
```
LLM_PROVIDER=gemini
GEMINI_API_KEY=your-key-from-google-ai-studio
```
Restart the server. `/api/health` shows which provider is active. With no key, the app runs on clearly labelled sample content, and it falls back to that automatically if the AI fails.
Supported providers: `gemini`, `anthropic`, and `openai_compatible` (OpenRouter, Groq, OpenAI).

## Tests and data
```powershell
pip install -r data-science/requirements.txt
python data-science/src/pipeline.py        # cleans data, rebuilds outputs/analytics.json
python data-science/src/funder_models.py   # country table, types, pace, clustering, priority → funder view data
python -m pytest tests/
```

## Deploy (Render, free)
New → Blueprint → pick this repo. `render.yaml` does the rest. Add `GEMINI_API_KEY` and set `LLM_PROVIDER=gemini` in the service's environment.

## Repository layout
```
backend/app/          FastAPI app: auth, learning loop, teacher API
backend/app/ai/       prompts, providers, validator, reuse-first generator, question bank
backend/static/       web frontend (plain HTML/CSS/JS, Chart.js bundled)
curriculum/           KICD-derived knowledge base + team annotations
evidence/             evidence cards behind the country briefs (future RAG corpus)
data-science/         raw data (untouched), pipeline, processed data, analytics output
docs/                 project docs, start with docs/HANDOVER.md
tests/                curriculum and API tests
```

## Working together
Branch per task, open a pull request, merge after review. Read `docs/HANDOVER.md` before starting; update `docs/IMPLEMENTATION_STATUS.md` and `docs/DEVELOPMENT_LOG.md` when done.

## Licensing and sources
Code is MIT-licensed (see `LICENSE`). **Exceptions:**
- `curriculum/` is structured from KICD curriculum designs, © Kenya Institute of Curriculum Development, all rights reserved. It is included for educational, non-commercial hackathon use with citations and is **not** covered by the MIT licence. Do not commit the KICD PDFs.
- `data-science/datasets/raw/` holds datasets provided by the hackathon organisers; their original terms apply.
- Avatars in `backend/static/avatars.js` are original drawings made for Edu-Bora. Fonts (Baloo 2, Nunito) load from Google Fonts under the SIL Open Font License.
- `backend/static/chart.umd.min.js` is Chart.js (MIT); `d3.min.js` is d3 (ISC); `topojson-client.min.js` is topojson-client (ISC); `world-110m.json` is derived from Natural Earth via world-atlas (public domain).
