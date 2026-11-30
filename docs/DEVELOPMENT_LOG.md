# Development Log

## 2026-11-30 — Partner review, pitch, demo script
**Changes**
- Added `docs/PARTNER_REVIEW.md`, `docs/DEPLOY_RENDER.md`, `pitch/index.html`, `pitch/DEMO_SCRIPT.md`.
- Pointed HANDOVER at the timed Final plan so it no longer reads as if no model and no split had been decided.

**Decisions and reasons**
- Did not invent a pace model, a clustering result, or a reuse rate. The three problem figures are printed as the plan’s headlines, with that status on the slide.
- Kenya 2009 is stated because the raw out-of-school file ends there for Kenya. Learning-adjusted years for 2020 are kept as a separate series.
- Did not create a Render account or a deploy manifest. There is no web app on the branch, and an account needs the team’s email.
- Deck specimen is labelled as not a screenshot, so a judge cannot mistake it for the live product.

## 2026-11-30 — Curriculum knowledge base
**Changes**
- Added `curriculum/kenya-cbc/integrated-science/` (manifest, grade-7/8/9 JSON, annotations).
- Added `backend/app/curriculum/` loader and `tests/test_curriculum.py`.
- Added docs: CURRICULUM_KNOWLEDGE_BASE, IMPLEMENTATION_STATUS, DEVELOPMENT_LOG, HANDOVER.

**Decisions and reasons**
- Curriculum stored as versioned JSON in the repo, not only in the database: reviewable in pull requests, diffable, and loadable without a running database.
- KICD-derived data and team annotations kept in separate files so our own judgements (SDG 12 mapping, prerequisites) are never shown as official curriculum.
- KICD `exclusions` are kept as explicit out-of-scope lists because they are the most effective guard against the LLM over-teaching.
- Reproduction and STI sub-strands restricted to teacher-approved content because the learners are minors.
- Used KICD June 2024 uploads ("formatted April 2024"), the latest found on kicd.ac.ke.
- Outcomes are paraphrased and cited rather than copied, because the designs are all-rights-reserved.

## 2026-11-30 — Repository setup
**Changes**
- Moved the knowledge base, loader, tests and docs into the Edu-Bora repo.
- Added raw hackathon datasets under `data-science/datasets/raw/`.
- Added README (overview, layout, team workflow, licensing), `.gitignore`, `CLAUDE.md`, `backend/requirements.txt`.

**Decisions and reasons**
- README carves `curriculum/` out of the MIT licence because it is derived from all-rights-reserved KICD material.
- `CLAUDE.md` added because both team members may use AI assistants; it points every session at HANDOVER first.
- `*.pdf` gitignored so KICD source PDFs are never committed by accident.
- `frontend/` and `data-science/src` not created yet, to avoid empty placeholder files.

## 2026-11-30 — MVP build (deadline 01:00 EAT, 1 Dec)
**Changes**
- `data-science/src/pipeline.py`: cleaning plus three analyses → `datasets/processed/`, `outputs/analytics.json`.
- `backend/app/`: config, SQLite db, auth, learning loop (`learning.py`), API (`main.py`), seed with demo and simulated students.
- `backend/app/ai/`: providers (Gemini, Claude, OpenAI-compatible, mock), prompts, validator, reuse-first generator, 78-item question bank.
- `backend/static/`: single-page frontend (student, teacher, analytics), Chart.js bundled.
- `curriculum/.../content-policy.json`: added exclusion and safety keyword lists used by the validator.
- `tests/test_api.py` (15 tests), `render.yaml`, `.env.example`, and docs for datasets, AI and API.

**Decisions and reasons (architecture change from the plan)**
- **Dropped Next.js and PostgreSQL for one FastAPI app plus SQLite plus a plain-JS frontend.** With about 13 hours left, one process with no build step and no database server has the fewest failure points and deploys as one free Render service. Swapping in PostgreSQL later means replacing `db.py`.
- **One AI call returns a whole lesson pack**, to keep requests within free-tier rate limits.
- **Reuse key is interest|level|language per sub-strand.** It is coarse enough to give real reuse, but still personalised.
- **Students see drafts for normal topics (labelled "awaiting teacher review")** so the loop works live. Restricted topics show nothing until approved.
- **Simulated students only have quiz history, never resource events**, so the SDG 12 reuse figures always reflect real use.
- **Mastery bands reuse the CBC rubric terms** so teachers read them without training.
