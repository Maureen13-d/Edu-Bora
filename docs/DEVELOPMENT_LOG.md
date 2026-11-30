# Development Log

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
