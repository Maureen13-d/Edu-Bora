# Implementation Status

_Last updated: 2026-11-30_

## Completed (implemented and tested)
- Curriculum knowledge base for Kenya CBC Integrated Science, Grades 7–9: 26 sub-strands, 121 learning outcomes.
- Team annotations: SDG 12 links, prerequisite graph, content policy.
- Loader with integrity validation, search, prerequisite lookup and LLM grounding context (`backend/app/curriculum/loader.py`). 15 tests passing.

## In progress
- Verification of Grade 8 and 9 outcome wording against the source PDFs.

## Partner deliverables, 30 Nov (drafted, not the product)
- Review of the repo as it stands: `docs/PARTNER_REVIEW.md`. Tests were run: 15 passed. No UI exists, so there are no screens in that review.
- Pitch deck: `pitch/index.html`. The three problem figures are the Final plan’s headlines. They are not a new calculation from the raw CSVs.
- Demo script and role proposal: `pitch/DEMO_SCRIPT.md`.
- Render runbook: `docs/DEPLOY_RENDER.md`. Account not created. Nothing to deploy until the MVP branch exists.

## Pending
- Dataset cleaning pipeline and analytics (Phase 5 groundwork)
- Repository foundation: FastAPI app, Next.js app, PostgreSQL schema, auth (Phase 2)
- Generation prompts and output validator (Phase 3)
- Kiswahili content

## Known issues
- Grade 9 assessment indicators missing for strands 2.0 and 3.0.
- No runnable app. `main` is empty and `feature/mvp` is not on the remote. The only code branch is `feature/curriculum-kb`.
- Pitch headlines (94 of 114, SSA out-of-school +6.9%, 6.5-year learning gap) are not reproducible from the raw CSVs with a method stored in the repo. Kenya’s out-of-school rows do stop in 2009; that one was checked.

## Unresolved decisions
- Which LLM provider to use.
- Whether to seed the KB into PostgreSQL or keep it as read-only JSON loaded at startup (current recommendation: JSON in repo as source of truth, seeded into a `curriculum_units` table for foreign keys).
