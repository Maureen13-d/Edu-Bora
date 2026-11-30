# Implementation Status

_Last updated: 2026-11-30 (hackathon day; deadline 01:00 EAT, 1 Dec)_

## Completed (implemented and tested; 38 tests passing; full flows clicked through in a browser)
- Curriculum knowledge base: Grades 7–9 Integrated Science, 26 sub-strands, 121 outcomes, plus SDG 12, prerequisite and content-policy annotations.
- Data pipeline and three analyses with limitations; analytics page with charts.
- Auth with student and teacher roles (demo accounts).
- Student flow: onboarding (grade, interest, language, hard topics) → diagnostic → recommendation → personalised lesson pack → quiz with feedback → mastery update → next recommendation.
- Reuse-first resource library with generation/reuse logging and SDG 12 efficiency metrics.
- Teacher: class overview, needs-support flags, hardest topics chart, student detail, assignments, library with approve/reject, versioned edits, neutral drafts for restricted topics.
- AI providers: Gemini, Claude, OpenAI-compatible, mock; validator; automatic fallback.
- Render deployment blueprint.
- Funder view (public): map with four layers, three findings, priority ranking with robustness, printable country briefs with evidence-card packages and a deaf-learners section. Models: problem types plus k-means check, pace to 2030, Moran's I and LISA, priority score robustness. 9 data tests (38 total).

- Kid-friendly redesign (Nairobi palette, Baloo 2 / Nunito): onboarding wizard with 12 original avatars, up to 3 interests (switchable inside a lesson), study-time tracking, "What I study most" donut with total-time clock, 16-week learning-days calendar, streaks. Teacher dashboard: class KPIs, students by grade, spotlight, quiz results by strand, mastery rings by strand. 42 tests.
- Interactive diagrams (cell, fire triangle, flower, urinary system, photosynthesis, atom builder) on 6 topics; lesson takeaways card; AI must cover every content-scope item.
- **Learning companion (agentic), 30 Nov 2026:** policy layer (consent, safeguarding, budget, retention, audit), 11 typed tools, orchestrator with AI planner + rule-based fallback, learner model with confidence, misconceptions, hypotheses and interventions, curriculum retrieval with source labels, study buddy panel, learner's own view, teacher Insights. Evaluation in docs/EVALUATION.md (honest: in simulation it does not yet beat simple baselines by much). Pilot: plan only (docs/PILOT_PLAN.md). 111 tests.
- Learning from mistakes: hint ladder on quick checks, "revisit step" after quiz errors, partial-credit mastery from every quick check, and a per-learner pattern (first-try rate) that adjusts lesson level ("How I learn"). 77 tests.
- Learning plan: every topic to work on, in order, after the check-in and on the home page.
- Lessons are taught in steps (lesson-pack-v2): each step explains one idea, shows a diagram the app draws (flow you step through, tap-to-reveal parts, or a side-by-side comparison) and ends with a quick check. Free PhET simulations are offered (loaded only on request) on 6 topics where one fits the KICD scope. Hand-written lessons for the 4 demo topics (G7 Mixtures, G7 Acids and bases, G8 Energy, G9 Atom) replace sample content when no AI is connected or the AI fails. 9 tests (70 total).
- Sign-ready lessons for deaf learners (`backend/app/ai/signready.py`): teacher turns any lesson into short sentences (≤ 15 words) with picture cues and draw hints, plus a list of science words chosen by code from the curriculum, each flagged "check with a Deaf educator", and a printable sign glossary with blank "agreed sign / agreed by" columns. AI version checked (sentence length, allowed pictures, outcome ids, terms); falls back to a no-AI version. Students see it only after teacher approval, via a "Simple words + pictures" button. 7 tests (61 total).
- Fixed: the hard-topics list could show the previous grade's topics if the page loaded slowly.

## Partner deliverables (drafted, merged in PR #1)
- Review: `docs/PARTNER_REVIEW.md` (written before the app was pushed; answered in HANDOVER).
- Pitch deck `pitch/index.html` and demo script `pitch/DEMO_SCRIPT.md`: **figures need updating** (see HANDOVER).
- Render runbook `docs/DEPLOY_RENDER.md`: variable names corrected to match the code. Account not yet created.

## Not verified
- Real AI providers have not been called from the build environment (no key, network blocked). The code paths are covered only up to the HTTP call. **Test with a real key before the demo.**
- Deployment on Render not yet run.

- Funder AI layer: BM25 evidence retrieval, AI country summary with citation and number checks (cached per country), "Ask the evidence" with a relevance threshold. 12 tests with a fake AI (54 total).

## Pending
- Verify evidence cards D04 and D06.

## Pending / out of scope today
- Grade 8 and 9 outcome wording checked against the KICD PDFs.
- Kiswahili quality check.
- PostgreSQL (SQLite used for the deadline).
- Teacher review of the 78-item question bank.

## Known issues
- Study time from the 12 simulated students is simulated; the teacher dashboard says how many students are simulated.
- Google Fonts need internet; without it the page falls back to system fonts.
- `main` is still the initial commit until the app is merged.
- Render free disk is temporary: the database resets (and re-seeds) on each restart.
- Mock content is template text, not real teaching prose.
