# Implementation Status

_Last updated: 2026-11-30 (hackathon day; deadline 01:00 EAT, 1 Dec)_

## Completed (implemented and tested; 29 tests passing; full flow clicked through in a browser)
- Curriculum knowledge base: Grades 7–9 Integrated Science, 26 sub-strands, 121 outcomes, plus SDG 12, prerequisite and content-policy annotations.
- Data pipeline and three analyses with limitations; analytics page with charts.
- Auth with student and teacher roles (demo accounts).
- Student flow: onboarding (grade, interest, language, hard topics) → diagnostic → recommendation → personalised lesson pack → quiz with feedback → mastery update → next recommendation.
- Reuse-first resource library with generation/reuse logging and SDG 12 efficiency metrics.
- Teacher: class overview, needs-support flags, hardest topics chart, student detail, assignments, library with approve/reject, versioned edits, neutral drafts for restricted topics.
- AI providers: Gemini, Claude, OpenAI-compatible, mock; validator; automatic fallback.
- Render deployment blueprint.
- Funder view (public): map with four layers, three findings, priority ranking with robustness, printable country briefs with evidence-card packages and a deaf-learners section. Models: problem types plus k-means check, pace to 2030, Moran's I and LISA, priority score robustness. 9 data tests (38 total).

## Not verified
- Real AI providers have not been called from the build environment (no key, network blocked). The code paths are covered only up to the HTTP call. **Test with a real key before the demo.**
- Deployment on Render not yet run.

## Pending: backend for the funder view (Maureen; spec in docs/FUNDER_TOOL.md)
- RAG brief endpoint, "Ask the evidence", deaf-learner sign-ready lesson tool.
- Verify evidence cards D04 and D06.

## Pending / out of scope today
- Grade 8 and 9 outcome wording checked against the KICD PDFs.
- Kiswahili quality check.
- PostgreSQL (SQLite used for the deadline).
- Teacher review of the 78-item question bank.

## Known issues
- Render free disk is temporary: the database resets (and re-seeds) on each restart.
- Mock content is template text, not real teaching prose.
