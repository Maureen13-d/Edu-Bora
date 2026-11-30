# Evaluation of the learning companion

**Bottom line (30 Nov 2026):** the companion works end to end, but in simulation its picture of each learner does **not yet** beat simple baselines by much. We report this as it is; a classroom pilot is the real test.

## 1. Curriculum retrieval (real curriculum, labelled questions)
`evaluation/rag_queries.json`: 39 learner-style questions labelled with the topic that should answer them, plus 5 off-curriculum questions. Written by the team (drafted by the AI assistant), not taken from real learners.

| Measure | Result |
|---|---|
| Right topic ranked first | **35 of 39 (90%)** |
| Off-curriculum questions refused | **4 of 5** ("solve" still matches "solvent") |
| Misses | lab spill safety, measuring cylinder, digestive system + teeth, element vs compound |

Some misses are gaps in the knowledge base itself (for example "conductor" and "insulator" are not in our Electrical Energy scope). Guarded by `tests/test_rag.py`.

## 2. Simulated learners (the agent loop)
`evaluation/simulate.py`. Each simulated learner has a hidden truth the companion cannot see: true mastery per outcome, 0 to 2 planted misconceptions from the catalogue, guess rate 0.25, slip rate 0.1, and one teaching approach that genuinely helps them (an explanation with that approach raises true mastery by 0.15; other approaches by 0.02). They talk to the real orchestrator with the rule-based planner (no AI calls). Baseline: the same learners, but explanations use a random approach.

Setup: topics IS-G7-2.1 (Mixtures) and IS-G8-3.1 (Energy), 40 learners per topic, 40 turns each, seeds 1, 2, 3 (240 learners in total). Raw output: `evaluation/results_multi.json`.

| Question | Measure | Result (mean, range over 3 seeds) | Reading |
|---|---|---|---|
| Does the knowledge state track the truth? | Mean absolute error, estimated vs true mastery (0 to 1) | 0.19 after 5 turns (0.18–0.21); 0.22 after 40 turns (0.21–0.22) | Tracks it, but does not sharpen: the truth moves as learners are taught, and recent evidence is weighted |
| Does it find planted misconceptions? (suspected) | Recall / precision | Recall **0.81** (0.81–0.81); precision **0.38** (0.36–0.40) | Notices most, but 6 in 10 suspicions are wrong; suspicions are shown as "seen once", never as facts |
| (confirmed) | Recall / precision | Recall **0.27** (0.23–0.33); precision **0.48** (0.38–0.56) | Stricter but still unreliable; guesses on 3–4-option questions often land on a misconception option |
| Does it pick the approach that helps? | Share of explanations using the learner's best approach | First half **0.30**; second half **0.32** (random = 0.25) | Slightly better than chance; about 15 explanations per learner is too few to learn a preference |
| Does adapting help learning? | Mean gain in true mastery | Adaptive **0.176** vs random approach **0.171** | No meaningful difference yet |

### What we changed because of the evaluation
1. One probe answer no longer confirms a misconception (it may be a guess); a second independent sign is needed.
2. A wrong answer only counts as a sign of a misconception if the question could tell the difference (another wrong option points elsewhere). Options passed over count as evidence against.
3. An explanation is credited as "helped" only if the next answers beat the mastery expected before it, so explanations are not credited when the learner already knew the idea.
4. The class-wide record of what works is weighted less, because each learner's best approach differs.

These raised confirmed-misconception precision in a single run from 0.42 to 0.78 (on 40 learners), but the three-seed run above shows the true figure is lower and varies (0.38–0.56). We report the larger run.

### What would improve it (next steps)
- Better diagnostic questions: distractors tied to different misconceptions, so one answer tells more.
- Bayesian Knowledge Tracing with per-item guess and slip, instead of a weighted average.
- Pool approach evidence across topics, and ask learners their preference earlier (a stated preference is strong evidence).
- With the AI planner: test whether its interpretations add anything over the rules (same harness, with a fake or real AI).

## 3. Not yet measured
- Real learners: whether explanations feel relevant, and whether learning improves (see `docs/PILOT_PLAN.md`).
- The AI planner on real conversations (the free tier allows about 40 planning calls a day).
- Faithfulness of AI-written explanations beyond the automatic check (cited sources must be among those retrieved).

## Reproduce
```
python evaluation/simulate.py                 # one run: 20 learners per topic, 30 turns, seed 2026
python -m pytest tests/test_evaluation.py     # the harness runs in the test suite (small, offline)
```
