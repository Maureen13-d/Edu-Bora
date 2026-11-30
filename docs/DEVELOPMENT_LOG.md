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

## 2026-11-30 — Funder view (dashboards first, backend later)
**Changes**
- `data-science/src/funder_models.py`: country table, problem types, k-means cross-check, pace to 2030, Moran's I/LISA, priority score with weight robustness → `outputs/countries.json`, `outputs/funder_summary.json` (copied to `backend/static/data/`).
- `data-science/src/map/`: builds ISO3-tagged world shapes and land-border adjacency (Natural Earth via world-atlas).
- `evidence/evidence_cards.json`: 20 cited evidence cards (Smart Buys 2023, Kenya textbooks trial, Ghana scholarships trial, UN SDG 2026, BU deaf research, Kenya Constitution).
- `backend/static/funder.js` and routing in `app.js`: public map, findings, ranking and printable country briefs; d3 and topojson-client bundled.
- `tests/test_funder.py`: 9 data consistency and honesty tests.
- `docs/FUNDER_TOOL.md`: methods, limits and backend spec.

**Decisions and reasons**
- Dashboards read static JSON, so they need no backend and can't break if the API is down. The RAG/LLM features are layered on top later.
- Rule-based types (not clustering) so funders can follow the logic. k-means is reported as a cross-check only.
- The planned "stay but learn little" type is kept and shown with its count of 0. It is a finding, not hidden.
- The earlier "94 of 114 too slow" figure counted stale data. With data from 2015 onwards only, it is 85 of 101 (70 too slow, 15 backwards), and Kenya is "data too old".
- Clustering is claimed only because the permutation test supports it (p < 0.001).
- Deaf-teacher evidence is labelled expert guidance, not proven.

## 2026-11-30 16:40 — Integrated with partner's work (PR #1)
**Changes**
- Replayed the MVP and funder-view commits on top of the partner's merged branch (no code conflicts; doc conflicts resolved by merging both sides).
- `DEPLOY_RENDER.md` and `render.yaml`: environment names now match `config.py` (`OPENAI_COMPAT_*`), OpenRouter as the provider; no Postgres needed (SQLite).
- Country brief notes when out-of-school data is old (Kenya: 2009), as the review asked.
- `FUNDER_TOOL.md`: "Headline figures" table answering the review's "out of which table?".
- HANDOVER: response to each review point and the deck/script lines the data now contradicts.

**Decisions and reasons**
- Did not edit the partner's deck or script; listed the needed changes instead, since the partner owns them.
- "94 of 114" is retired: it counted pre-2015 data. The reproducible figure is 85 of 101.

## 2026-11-30 17:30 — Kid-friendly redesign, study time, teacher dashboard
**Changes**
- `backend/app/study.py`, `study_sessions` table, column migration in `db.py`: lesson time is recorded while the page is visible; summaries for the donut, calendar and streak.
- Profiles hold up to 3 interests and an avatar. Lessons can be re-themed with `?interest=`; each interest is its own reusable library entry.
- `backend/static/avatars.js`: 12 original SVG avatars (Kenyan wildlife with Swahili names, plus a robot and an astronaut).
- Student UI rebuilt: onboarding wizard, savanna-dusk welcome banner, recommendation card, topic cards by strand, study donut with clock, learning-days calendar, lesson timer and interest switcher.
- Teacher dashboard rebuilt after the team's reference (screenshot 5): KPIs, students by grade, spotlight, quiz results by strand, mastery rings.
- Seed: simulated students get avatars, interests and simulated study history. A "student with history" demo login (Faith, simulated) shows a filled dashboard.

**Decisions and reasons**
- Copyrighted characters (Disney, SpongeBob) were requested for avatars but are not used. Original animal avatars are used instead and are culturally closer to Kenyan learners.
- Hard-topics race fixed with a request token: a slow answer for an earlier grade is ignored.
- Study time is counted only while the tab is visible, sent at most 120 s per report, and capped at 3 h per session, so a lesson left open cannot inflate the figures.
- Palette from Nairobi (jacaranda, acacia, savanna sun, Nakuru flamingo) to avoid a generic edtech look. The bold element is only the welcome banner.

## 2026-11-30 18:40 — Funder AI layer (RAG)
**Changes**
- `backend/app/evidence.py`: BM25 retrieval over evidence cards, AI country summary with validator and per-country cache (`funder_briefs` table), "Ask the evidence" with relevance threshold and rate limit.
- Funder view: "Funder summary" panel on each brief (citations jump to the cards) and an "Ask the evidence" box with example questions.
- `tests/test_evidence.py` (12 tests, fake AI). `docs/DEAF_TOOL_SPEC.md` for the teammate building the sign-ready tool.

**Decisions and reasons**
- BM25, not embeddings: about 20 cards, explainable scores, nothing to download, runs on Render's free tier.
- Caution cards are always retrieved, so "books alone rarely work" can never be dropped by ranking.
- The number check blocks any statistic not in the country's own data: the most likely way an AI summary could mislead a funder.
- Summaries are cached per country, so each country costs at most one AI call (the same reuse logic as lessons).

## 2026-11-30 21:00 — Sign-ready lessons for deaf learners
**Changes**
- `backend/app/ai/signready.py`: key science words picked by code (curriculum scope and outcomes ∩ lesson text, verbs and everyday words skipped), AI rewrite with a validator, and a no-AI fallback (sentence splitting + keyword picture cues).
- Endpoints: `POST /api/teacher/resources/{id}/sign-ready`, `GET /api/student/sign-ready/{id}`; lesson responses carry `sign_ready_id`.
- Teacher review screen with draw hints and a printable glossary; student "Simple words + pictures" view (study time still counted).
- `tests/test_signready.py` (7 tests).

**Decisions and reasons**
- Stored as a resource row (`personalisation_key = sign_ready|<lesson key>`, `parent_id` = lesson): reuses review, versioning and the library, no schema change. Restricted-topic lookups exclude these rows so one can never be served as the main lesson.
- Key words are chosen by code, not the AI, so the AI cannot invent terms; the AI only writes meanings and picks pictures from a fixed list of 30 emoji.
- Sign-ready versions cannot be edited (only approved or rejected): an edit would bypass the checks. Teachers edit the full lesson and make a new version.
- Meanings in the no-AI version are taken only from sentences that explain something; otherwise left blank for the teacher, rather than filled with a list fragment.
- Nothing claims a sign exists or that this improves learning (no KSL dictionary; D06 is expert guidance).

## 2026-11-30 20:30 — Lessons taught in steps, with pictures and simulations
**Why:** Maureen found the lessons bland: with no AI connected, every topic showed the sample template ("In this part we look at…"), and even AI lessons were plain blocks of text.

**Changes**
- Prompt `lesson-pack-v2`: each section is one step with a plain-language explanation, a `picture` (flow, parts or compare: short labels the app draws, so no image model is needed) and a `try_it` check with 3 options. Filler phrases are banned in the prompt.
- Validator `tidy_steps`: a malformed picture or check is removed with a warning instead of rejecting the whole lesson.
- Lesson screen: one step at a time with progress dots, a flow diagram revealed step by step, tap-to-reveal part cards, side-by-side comparisons and instant feedback on checks. Teacher review shows the pictures and the check answers.
- `backend/app/ai/authored_lessons.json`: hand-written lessons for IS-G7-2.1, IS-G7-2.2, IS-G8-3.1 and IS-G9-1.1 (source "authored", shown as "Edu-Bora lesson"), used whenever the AI is missing or fails. Answer positions are shuffled with a fixed seed. They were drafted by the AI assistant from the curriculum scope and are drafts until a teacher approves them.
- `curriculum/.../annotations/simulations.json`: PhET simulations for 6 sub-strands; the lesson response carries `simulation`.
- `tests/test_lesson_steps.py` (9 tests).

**Decisions and reasons**
- Evidence: Mayer's multimedia principles (words + graphics, segmenting into learner-paced parts, generative activity such as self-tests) have consistent positive effects in lab studies; classroom effects are less studied.
- Diagrams drawn from labels, not generated images or videos: no image model, nothing to verify for copyright, works on slow connections, and a teacher can check every label.
- No videos: they could not be produced or verified in time and cost learners mobile data. PhET simulations load only when the learner taps the button.
- Build an Atom was not mapped to IS-G9-1.1 because it shows the periodic table, which KICD lists as out of scope.
- PhET licence: historical HTML simulations are CC BY 4.0 with attribution shown next to the simulation; terms for versions published after 29 March 2026 must be checked before a public launch.
- Old lessons stay in the library (reuse-first), so reset the database (or reject old lessons) to see the new format.

## 2026-11-30 21:00 — Full learning plan instead of one next topic
**Why:** after the check-in quiz the learner only saw one topic to work on, even when they missed several.

**Changes**
- `learning.plan()`: every topic that needs work, in order: teacher assignments, weak topics (weakest first, each preceded by a weak foundation topic it builds on), topics to practise, topics the learner said are hard, then new topics. `recommend()` is now the first item of the plan, so the two always agree.
- `plan` is returned by the diagnostic, progress and quiz endpoints; shown as "Your learning plan" after the check-in and "My learning plan" on the home page.
- Picture cards: cards with nothing to reveal are plain labels; sample content only draws a diagram when the scope is a real short list.

## 2026-11-30 21:15 — Interactive diagrams, full-scope lessons, takeaways
**Changes**
- `backend/static/figures.js`: original, tap-to-explore diagrams (no copyrighted images) for topics without a simulation: animal and plant cell (IS-G8-2.1, light-microscope parts only, matching the KICD scope), fire triangle (IS-G8-1.3), flower (IS-G9-2.3), urinary system (IS-G7-3.2), photosynthesis (IS-G9-2.1), and an atom builder for the first 20 elements (IS-G9-1.1) that draws shells, protons and neutrons.
- Lesson page: "In this lesson you will learn" overview, "Look closer" diagrams, "In real life" card, "Lesson takeaways" card, "Test yourself" flashcards.
- Prompt: every content_scope item must be taught fully (one step per item, 4-7 steps); key points are now takeaways covering every step. Sample content shows every scope item and no filler.

**Decisions and reasons**
- Drawn diagrams rather than photos: original work (no licence checks), light on data, and each part can be tapped and explained. Real micrographs could be added later from openly licensed sources with attribution.

## 2026-11-30 21:40 — Learning from mistakes, and a learner model that adapts
**Why:** Maureen wants the system to learn how each learner learns, and to explain from a wrong answer instead of sending the learner back to the start.

**Changes**
- Quick checks: hint ladder. First wrong answer → a clue (the sentence in the step that best matches the right answer is highlighted) plus the AI's explanation of that option if it wrote one. Second wrong answer → the answer, explained. No restart.
- Quiz review: each wrong answer shows why that option is wrong (AI lessons) and a "Revisit step N" button that opens only the step teaching that outcome.
- `practice_events` table and `POST /api/student/practice/{resource_id}`: every quick check updates outcome mastery a little (weight 0.15) with partial credit: first try 1.0, after a clue 0.5, after the answer 0.25.
- `learning.learning_pattern()`: first-try rate over the last 20 checks → style new / steady / flying / needs_support. `personal_level()` moves the lesson level down a step for learners who need support and up to stretch for learners flying through. Shown to the learner as "How I learn".
- Prompt: the AI writes feedback for every wrong option (quick checks and quiz). Quiz option feedback stays on the server and is returned only after answering.
- `tests/test_learning_from_mistakes.py` (6 tests).

**Decisions and reasons**
- Explainable rules rather than a trained model: no learner data exists yet to train or validate one, and teachers can see why a level changed. Bayesian Knowledge Tracing is the natural next step once real usage data exists.

## 2026-11-30 23:30 — Agentic learning companion (Phases A, B, C; D planned)
**Why:** the team asked for an AI that progressively understands each learner, tries a teaching approach, checks whether it worked and changes it, instead of fixed rules only. Proposal reviewed in the team doc (architecture audit and proposal); the team chose to build all phases today.

**Changes:** see docs/AGENT_ARCHITECTURE.md. New: `backend/app/agent/` (policy, tools, orchestrator), `learner_model.py`, `curriculum/rag.py`, `static/companion.js`, misconception catalogue, `evaluation/` (labelled retrieval questions, simulated learners), tests `test_learner_model`, `test_rag`, `test_companion`, `test_evaluation`.

**Decisions and reasons**
- The AI plans, code decides: actions come from a fixed list; plans are validated; hypotheses are allow-listed and banned labels (learning styles, ability, health, family, emotions) are rejected in code.
- A rule-based planner is always available, so the companion works on the free tier (50 requests a day) and when the AI is down.
- Every explanation is followed by a check question, so whether it helped is measured, not assumed.
- Guardian consent before any learner memory; transcripts deleted after 14 days; only the safeguarding lead can read a transcript, and every look is logged.
- Evaluation changed the design (see docs/EVALUATION.md): one sign no longer confirms a misconception; a sign must come from a question that can tell the difference; "helped" must beat expected mastery; the class prior is weaker.
- Honest result: in simulation the companion does not yet beat a random-approach baseline on learning gain (0.176 vs 0.171), and confirmed-misconception precision is 0.38–0.56. Next steps are listed in EVALUATION.md.
