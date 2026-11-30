# Partner review

30 Nov 2026, for Maureen and the Claude session on her side. This is the 13:30 pass: pull the repo, run it, list what is broken or confusing. There are no screens yet. The list below is the product as it actually is.

## What I ran

- Branch `feature/curriculum-kb` at `3bcb97f`. `main` is still the empty initial commit. There is no `feature/mvp` branch.
- `python -m pytest tests/` — 15 passed.
- `python -m backend.app.curriculum.loader` loads. Grades 7–9, 26 sub-strands, 121 outcomes.
- No server, no frontend, no `.env`, no login. I cannot click through as Amina, Brian, or the teacher. That path is described in the final plan and is not in the repo.

## Fix these before anything else

1. **The two plans disagree about what today is.** The Checklist sheet still starts from “merge `feature/curriculum-kb`” and leaves most of the build as TBD. The Final plan sheet is a different product: country model, evidence cards, map, briefs, a lesson tool, then a live demo tonight. HANDOVER still says no application and no ML model. Anyone who starts from HANDOVER will build the smaller thing and miss the 01:00 submit. Pick the Final plan as the one we are executing, and write that into HANDOVER in the same pull request that merges the knowledge base.

2. **There is nothing to deploy at 16:30.** Render has no app to receive. The MVP patch (`feature/mvp`) has not been pushed. The classroom click-through and the phone test are blocked on that branch, not on a Render setting.

3. **The three pitch headlines are not recomputable from the raw CSVs.** The Final plan locks them: 94 of 114 too slow, Sub-Saharan Africa out-of-school +6.9%, a 6.5-year learning gap. I will say them, because they are the agreed figures. I could not reproduce them from `data-science/datasets/raw` with a method that is written down. A judge who asks “out of which table?” will get silence. Please attach a one-page note to the country table: definition, year, which 114, and why enrolment is a proxy for pace rather than completion. Until that note exists, the deck footnotes them as plan headlines, not as a fresh calculation.

4. **Kenya’s out-of-school series really does stop in 2009.** I checked `out_of_school_children.csv`. Kenya’s last row is 2009 (male 837,895, female 1,086,070). Learning-adjusted years for Kenya do exist later (2020: 8.47). The country brief should say “out-of-school data too old (2009)”, not “Kenya has no recent data” in general.

5. **Grade 8 and 9 wording is still unverified**, and Grade 9 assessment indicators are empty for strands 2.0 and 3.0. The demo topic in the plan is Grade 8 energy, `IS-G8-3.1`. That is the right topic. If a judge asks whether the outcome text is the KICD sentence, the honest answer is: Grade 7 was structured from the full design; Grade 8 and 9 still need the PDF check. Do not tighten that wording in the demo as if it were quoted.

6. **I am not a collaborator yet**, or at least the Checklist still has that as to-do. I could fetch the public repo. I have not pushed. Add the partner on GitHub before the evening so the deck and the review can be reviewed as a pull request rather than pasted into chat.

## What is in good shape

- The knowledge base is the right source of truth. KICD-derived files and team annotations are separate. Tests check ids, lesson totals, the prerequisite graph, and the content policy.
- Restricted sub-strands `IS-G7-3.1` and `IS-G8-2.3` are teacher-approved only. Keep that. The learners are about 12–15. Do not personalise those topics to make the demo feel smarter.
- Safety rules for practicals are specific (dry cells only, no tasting reagents, no student-lit fires). They should be in the generation prompt, not only in the JSON.
- Licensing carve-out for `curriculum/` is clear. Do not paste KICD pages into the app or the deck.

## Confusing on purpose, so we do not “fix” them by accident

- Outcomes are paraphrased, not copied. That is a rights decision, not missing content.
- Raw CSVs include `OWID_*` aggregates and must not be edited. Cleaning writes to `datasets/processed`.
- Country rows are not learners. Nothing in the four files can say how Amina or Brian is doing.

## Demo roles, as a proposal

Partner presents the problem and the close, and owns the backup recording. Maureen drives the live product. She is building the map, the briefs, and the lesson tool, and she is the person who knows which click is safe. If you would rather narrate the model yourself, say so before the 21:45 rehearsal and we swap. The script is in `pitch/DEMO_SCRIPT.md`. The deck is `pitch/index.html`.
