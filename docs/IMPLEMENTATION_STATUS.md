# Implementation Status

_Last updated: 2026-11-30_

## Completed (implemented and tested)
- Curriculum knowledge base for Kenya CBC Integrated Science, Grades 7–9: 26 sub-strands, 121 learning outcomes.
- Team annotations: SDG 12 links, prerequisite graph, content policy.
- Loader with integrity validation, search, prerequisite lookup and LLM grounding context (`backend/app/curriculum/loader.py`). 15 tests passing.

## In progress
- Verification of Grade 8 and 9 outcome wording against the source PDFs.

## Pending
- Dataset cleaning pipeline and analytics (Phase 5 groundwork)
- Repository foundation: FastAPI app, Next.js app, PostgreSQL schema, auth (Phase 2)
- Generation prompts and output validator (Phase 3)
- Kiswahili content

## Known issues
- Grade 9 assessment indicators missing for strands 2.0 and 3.0.

## Unresolved decisions
- Which LLM provider to use.
- Whether to seed the KB into PostgreSQL or keep it as read-only JSON loaded at startup (current recommendation: JSON in repo as source of truth, seeded into a `curriculum_units` table for foreign keys).
