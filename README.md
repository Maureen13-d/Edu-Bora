# Edu-Bora

AI-powered adaptive learning for Kenya's CBC Junior School (Grades 7–9), starting with Integrated Science.

**One curriculum. Multiple learning experiences. Better learning outcomes. Less resource waste.** (SDG 12)

## What it does
- **Students** get explanations and quizzes adapted to their interests, level and language, all tied to official KICD learning outcomes.
- **Adaptive loop:** study → quiz → find gaps → recommend what to do next, tracked per topic.
- **Teachers** review and approve AI-generated materials, see weak topics and who needs support.
- **Reusable library:** approved materials are reused before anything new is generated. This cuts cost and waste and is the core of our SDG 12 case.
- **Education analytics:** findings from the hackathon datasets (out-of-school children, gender gaps, learning-adjusted years of school).

## Repository layout
```
curriculum/      Curriculum knowledge base (KICD-derived JSON + team annotations)
backend/         FastAPI app (curriculum loader so far)
frontend/        Next.js app (not started)
data-science/    Dataset pipeline; datasets/raw is never edited, outputs go to datasets/processed
tests/           Automated tests
docs/            Project documentation; start with docs/HANDOVER.md
```

## Stack (proposed)
Next.js + TypeScript · FastAPI (Python) · PostgreSQL · an LLM API called only from the backend · pandas / scikit-learn · Recharts

## Setup
```bash
python -m pip install -r backend/requirements.txt
python -m pytest tests/
```
Environment variables will be listed here as they are introduced. Never commit API keys; use a local `.env` (gitignored).

## Working together
1. Pull `main`, then create a branch per task: `git checkout -b feature/<short-name>`.
2. Commit small, push the branch, open a pull request; the other person reviews and merges.
3. Before starting any session (human or AI), read `docs/HANDOVER.md`. When you finish something, update `docs/IMPLEMENTATION_STATUS.md` and add an entry to `docs/DEVELOPMENT_LOG.md`.
4. Only mark a feature complete once it is implemented and tested.

## Licensing and sources
Code in this repository is MIT-licensed (see `LICENSE`).

**Exceptions:**
- `curriculum/` is structured from KICD curriculum designs, which are © Kenya Institute of Curriculum Development, all rights reserved. It is included for educational, non-commercial hackathon use with citations, and is **not** covered by the MIT licence. Do not commit the KICD PDFs.
- `data-science/datasets/raw/` holds the datasets provided by the hackathon organisers; their original source terms apply.
