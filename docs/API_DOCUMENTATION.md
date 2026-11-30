# API

All JSON. Authenticated calls send `Authorization: Bearer <token>` from `/api/auth/login`. Errors return `{"detail": ...}` with 401 (not signed in), 403 (wrong role), 404, 409 (onboarding needed) or 422 (invalid input). Interactive docs are at `/docs` when the server runs.

## Public
| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Status and active AI provider |
| POST | /api/auth/login | `{username, password}` → `{token, role, display_name, user_id}` |
| GET | /api/me | Current user (+ profile for students) |
| GET | /api/options | Interest, language and avatar choices |
| GET | /api/curriculum/{grade} | Sub-strands with outcomes, restricted flag, SDG 12 hook |
| GET | /api/analytics | Dataset findings (`data-science/outputs/analytics.json`) |

## Funder (public, no sign-in)
| Method | Path | Purpose |
|---|---|---|
| POST | /api/funder/brief/{code} | AI summary for a country from retrieved evidence cards (cached per country; falls back to cards) |
| POST | /api/funder/ask | `{question}` (3–300 chars) → answer citing cards, or "not covered"; 10/min per visitor |

## Student
| Method | Path | Purpose |
|---|---|---|
| POST | /api/student/profile | `{grade, interests[1–3], avatar, language, difficult_topics[]}`. The first interest is the default for lessons. `interest` (single) is still accepted |
| GET | /api/student/diagnostic | One question per topic in the grade (no answers sent) |
| POST | /api/student/diagnostic | `{answers: {question_id: option_index}}` → results + recommendation |
| GET | /api/student/progress | Mastery per topic, recent attempts, recommendation, `plan` (every topic to work on, in order), `study` (total minutes, minutes per strand, top topics, 16-week calendar, sessions this month, streak) |
| GET | /api/student/lesson/{sub_strand_id}?level=&interest= | Reused or newly generated lesson pack (quiz answers removed; each step's `try_it` keeps its answer, as it is practice marked in the browser); `interest` must be one of the learner's interests; `simulation` is a PhET simulation for the topic or null |
| POST | /api/student/study/start | `{sub_strand_id, resource_id}` → `{session_id}`: starts timing a lesson |
| POST | /api/student/study/{session_id} | `{seconds}` adds visible time (max 120 s per call, 3 h per session) |
| GET | /api/student/sign-ready/{resource_id} | Plain-language + pictures version; approved only (404 otherwise). The lesson response carries `sign_ready_id` when one is approved |
| POST | /api/student/practice/{resource_id} | `{step, attempts}` from a quick check → small mastery update with partial credit; returns the learner's `pattern` |
| POST | /api/student/quiz/{resource_id} | `{answers: [option_index]}` → per-question feedback, mastery before/after, recommendation |

## Teacher
| Method | Path | Purpose |
|---|---|---|
| GET | /api/teacher/overview | Students (with avatar, study minutes, improvement), needs-support flags, hardest topics, resource efficiency, `class` (grades, quiz results by strand, mastery by strand, spotlight, study this week) |
| GET | /api/teacher/students/{id} | Mastery per topic, weakest outcomes, attempts, assignments |
| GET | /api/teacher/resources?status= | Library list with times served |
| GET | /api/teacher/resources/{id} | Full pack incl. answers and warnings |
| POST | /api/teacher/resources/{id}/review | `{action: approve|reject, note}` |
| POST | /api/teacher/resources/{id}/edit | `{content}` → new approved version; old one kept as superseded |
| POST | /api/teacher/resources/{id}/sign-ready | Make (or reuse) a draft sign-ready version of a lesson: short sentences, picture cues, flagged science words. Cannot be edited, only approved or rejected |
| POST | /api/teacher/resources/generate | `{sub_strand_id, language}` → neutral draft (used for teacher-led topics) |
| POST | /api/teacher/assignments | `{student_id, sub_strand_id, note}` |

## Learning companion
| Method | Path | Purpose |
|---|---|---|
| POST | /api/student/companion/{resource_id} | `{step, event}`; event = `{type:"open"}`, `{type:"message", text}`, `{type:"answer", item_id, option}` or `{type:"feedback", helpful}` → companion messages (text, reason, item, sources, action, approach, planner). 403 without guardian consent or on restricted topics; 429 over the daily turn limit |
| GET | /api/student/companion/{resource_id}/history | Last 30 messages and consent status |
| GET | /api/student/learner-model | What Edu-Bora believes: stated, observed, knowledge with confidence, misconceptions, inferred guesses |
| POST | /api/student/learner-model/hypotheses/{id}/reject | "That's not right": closes a guess for good |
| GET | /api/teacher/insights | Misconceptions by status, what approaches worked by topic, learners needing a person, AI-proposed misconceptions, consent list, safeguarding summary (lead) |
| POST | /api/teacher/misconceptions/{id}/review | `{action: approve|reject}` for an AI-proposed misconception |
| POST | /api/teacher/students/{id}/consent | `{given, note}`; withdrawing deletes the learner's companion memory |
| GET | /api/teacher/safeguarding | Alerts (safeguarding lead only) |
| GET | /api/teacher/safeguarding/{id}/transcript | Chat around an alert (lead only, within 14 days, audited) |
| POST | /api/teacher/safeguarding/{id}/acknowledge | Mark followed up |
