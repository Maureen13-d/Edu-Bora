# API

All JSON. Authenticated calls send `Authorization: Bearer <token>` from `/api/auth/login`. Errors return `{"detail": ...}` with 401 (not signed in), 403 (wrong role), 404, 409 (onboarding needed) or 422 (invalid input). Interactive docs are at `/docs` when the server runs.

## Public
| Method | Path | Purpose |
|---|---|---|
| GET | /api/health | Status and active AI provider |
| POST | /api/auth/login | `{username, password}` → `{token, role, display_name, user_id}` |
| GET | /api/me | Current user (+ profile for students) |
| GET | /api/options | Interest and language choices |
| GET | /api/curriculum/{grade} | Sub-strands with outcomes, restricted flag, SDG 12 hook |
| GET | /api/analytics | Dataset findings (`data-science/outputs/analytics.json`) |

## Student
| Method | Path | Purpose |
|---|---|---|
| POST | /api/student/profile | `{grade, interest, language, difficult_topics[]}` |
| GET | /api/student/diagnostic | One question per topic in the grade (no answers sent) |
| POST | /api/student/diagnostic | `{answers: {question_id: option_index}}` → results + recommendation |
| GET | /api/student/progress | Mastery per topic, recent attempts, recommendation |
| GET | /api/student/lesson/{sub_strand_id}?level= | Reused or newly generated lesson pack (quiz answers removed) |
| POST | /api/student/quiz/{resource_id} | `{answers: [option_index]}` → per-question feedback, mastery before/after, recommendation |

## Teacher
| Method | Path | Purpose |
|---|---|---|
| GET | /api/teacher/overview | Students, needs-support flags, hardest topics, resource-efficiency metrics |
| GET | /api/teacher/students/{id} | Mastery per topic, weakest outcomes, attempts, assignments |
| GET | /api/teacher/resources?status= | Library list with times served |
| GET | /api/teacher/resources/{id} | Full pack incl. answers and warnings |
| POST | /api/teacher/resources/{id}/review | `{action: approve|reject, note}` |
| POST | /api/teacher/resources/{id}/edit | `{content}` → new approved version; old one kept as superseded |
| POST | /api/teacher/resources/generate | `{sub_strand_id, language}` → neutral draft (used for teacher-led topics) |
| POST | /api/teacher/assignments | `{student_id, sub_strand_id, note}` |
