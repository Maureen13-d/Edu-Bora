# Curriculum Knowledge Base — Kenya CBC Integrated Science, Grades 7–9

## Purpose
The single source of truth for *what* the platform teaches. Every generated explanation, quiz item and flashcard must reference a sub-strand id and the learning-outcome ids it targets. This is what makes personalisation "one curriculum, many experiences" rather than free-form chat.

## Sources
| Grade | KICD document | Edition | ISBN | Extraction |
|---|---|---|---|---|
| 7 | Integrated Science Grade 7 Design (formatted April 2024) | 1st pub. 2022, rev. 2024 | 978-9914-52-948-7 | Structured from full text |
| 8 | Integrated Science Grade 8 Design (formatted April 2024) | 1st pub. 2023, rev. 2024 | 978-9914-52-947-0 | Structured from a summary — **verify** |
| 9 | Integrated Science Grade 9 Design (formatted April 2024) | 1st pub. 2024 | 978-9914-52-946-3 | Structured from a summary — **verify** |

URLs are in `manifest.json`. Retrieved 2026-11-30 from kicd.ac.ke (June 2024 uploads). Older February 2024 uploads also exist on the KICD site; we use the June 2024 "formatted April 2024" versions.

**Rights:** the designs are "All rights reserved". We store structured metadata and paraphrased outcomes with citations. Do not commit the PDFs or paste long verbatim passages into the app.

## Layout
```
curriculum/kenya-cbc/integrated-science/
  manifest.json            subject metadata, competencies, sources
  grade-7.json             KICD-derived: strands → sub-strands → outcomes
  grade-8.json
  grade-9.json
  annotations/             TEAM-authored, not KICD
    sdg12.json             sub-strand → SDG 12 target + curriculum hook
    prerequisites.json     prerequisite graph for adaptive remediation
    content-policy.json    restricted topics + practical-safety rules
backend/app/curriculum/loader.py   load, validate, lookup, grounding_context()
tests/test_curriculum.py
```

## Identifiers
- Sub-strand: `IS-G{grade}-{strand}.{sub}` e.g. `IS-G8-2.2`
- Outcome: `IS-G8-2.2-b`
- Outcome `domain`: knowledge | skill | attitude. Quizzes assess knowledge and skill outcomes; attitude outcomes are covered by reflection prompts, not graded.

## Sub-strand record
`title`, `suggested_lessons`, `content_scope` (what is taught), `exclusions` (what KICD says *not* to teach — passed to the LLM as out-of-scope), `learning_outcomes`, `key_inquiry_questions`, `suggested_experiences`, `core_competencies`, `values`, `pcis`, `links_to_learning_areas`, `assessment_indicators` (rubric rows).

## Coverage
| Grade | Strands | Sub-strands | Outcomes | Lessons |
|---|---|---|---|---|
| 7 | 4 | 9 | 38 | 150 |
| 8 | 3 | 8 | 37 | 150 |
| 9 | 3 | 9 | 46 | 150 |

## Team annotations
- **SDG 12** (`sdg12.json`): 14 sub-strands linked to targets 12.2, 12.4, 12.5, 12.8. `direct` = theme is in the KICD content (e.g. lab-waste disposal in G7 2.2, renewable sources in G8 3.1, agrochemicals and pollinators in G9 2.3). `contextual` = neutral topic taught through a sustainability context.
- **Prerequisites** (`prerequisites.json`): 18 edges, acyclic, never pointing from a later grade to an earlier one. Used when a learner fails a sub-strand: recommend its `hard` prerequisites first.
- **Content policy** (`content-policy.json`): G7 3.1 and G8 2.3 (reproduction, adolescence, STIs) are `teacher_approved_only` — no interest-based personalisation or fresh generation. Five practical sub-strands carry safety rules injected into prompts.

## How the AI engine uses it
`get_kb().grounding_context(sub_strand_id)` returns the minimal payload for a prompt: scope, out-of-scope, outcomes with ids, inquiry questions, SDG 12 hook, safety rules, and whether personalisation is allowed. Generated output must return the outcome ids it covers; the validator rejects items whose ids are not in that sub-strand.

## Validation (runs on every load)
Id formats and uniqueness; outcome ids nested under their sub-strand; known competencies; lesson totals = 150 per grade; annotations reference real sub-strands; prerequisite graph acyclic and grade-forward.

## Known source issues
- G7 table of contents lists three strands; the summary table and body have four (Force and Energy is missing from the TOC).
- G7 Appendix 2 uses old numbering (2.3 Solid–Liquid Mixture Separation, 4.2 Electrical Energy, 4.3 Magnetism) and the body labels Magnetism "4.2.1". We follow the summary table.
- G9 body labels Interdependence of Life "2.3"; the summary table says 2.4. We use 2.4.
- G9 assessment indicators are recorded only for strand 1.0; strands 2.0 and 3.0 are empty pending verification.

## Open items
1. Verify Grade 8 and 9 outcomes against the PDFs (see HANDOVER).
2. Kiswahili titles and outcomes.
3. Teacher review of the SDG 12 links and prerequisite edges.
