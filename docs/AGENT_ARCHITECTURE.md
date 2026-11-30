# Learning companion: architecture

Full proposal and reasoning: the team doc "Edu-Bora: Agentic Learning Companion — Architecture Audit and Proposal" (claude.ai artifact J2X9ZnCu2zY5aYuaActmFL). This file is the in-repo summary of what was built.

## Principle
The AI plans one teaching action per learner turn; code decides whether it is allowed, runs it, and validates anything saved. When the AI is unavailable, over budget, or breaks a rule, a rule-based planner uses the same learner model and tools.

## Components
| Component | File | Role |
|---|---|---|
| Policy layer | `backend/app/agent/policy.py` | Guardian consent, safeguarding screen (Childline Kenya 116, alert to the safeguarding lead), allowed actions, curriculum scope, output screen, AI budget (`AI_DAILY_LIMIT`, default 40), turns per learner, 14-day transcript retention, audit log |
| Tools (11, typed with Pydantic) | `backend/app/agent/tools.py` | retrieve curriculum, history, knowledge state, resources; generate explanation, diagnostic question, practice; assess response; update learner model; recommend; save session |
| Orchestrator | `backend/app/agent/orchestrator.py` | observe → interpret → plan (AI or rules) → act → evaluate → update, one AI call per turn at most (plus one for an AI explanation when no team-written fix exists) |
| Learner model | `backend/app/learner_model.py` | Knowledge state (Beta per outcome: mastery + confidence), misconceptions (suspected / confirmed / resolved, with signs and counter-signs), hypotheses (allow-listed categories, banned labels, evidence required, learner can reject, expire after 30 days), interventions (judged against expected mastery), Thompson sampling over approaches, episodes, the learner's own view |
| Curriculum retrieval | `backend/app/curriculum/rag.py` | BM25 over stems of KICD outcomes, scope and inquiry questions plus Edu-Bora lessons, each labelled by source; restricted topics excluded; insufficient-source refusal |
| Misconception catalogue | `curriculum/.../annotations/misconceptions.json` | 15 misconceptions for the 4 demo topics: signals, probe question, a fix per approach. AI proposals wait for teacher approval |
| Screens | `backend/static/companion.js` | "Talk it through" panel, "What Edu-Bora thinks about my learning", teacher Insights (misconceptions, what worked, needs a person, proposals, consent, safeguarding) |

## Memory
| Store | Table(s) | Kept |
|---|---|---|
| Working memory | `companion_messages` (last 6 turns sent to the planner) | 14 days, then deleted |
| Episodic | `episodes` (evidence summary every 10 turns) | While enrolled |
| Knowledge state | `knowledge_state`, `outcome_mastery` | While enrolled |
| Semantic / preference | `hypotheses` (stated, inferred), approach record from `interventions` | Hypotheses expire after 30 days unobserved; learner can reject |
| Misconceptions | `learner_misconceptions` | Resolved after two right answers in a row |
Withdrawing consent deletes the learner's messages, items, hypotheses and episodes.

## What teachers never see
Inferred hypotheses, chat transcripts (except the safeguarding lead, for 14 days, logged), or any label about personality, ability, health, family or emotions (blocked in code).

## Evaluation
See `docs/EVALUATION.md`: retrieval 35 of 39 (90%); in simulation the learner model tracks learners but does not yet beat simple baselines by much.
