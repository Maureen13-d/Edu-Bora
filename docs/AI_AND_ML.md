# AI and Adaptive Logic

## Providers (`backend/app/ai/providers.py`)
One interface, chosen by `LLM_PROVIDER`: `gemini`, `anthropic`, `openai_compatible` (OpenRouter, Groq, OpenAI) or `mock`.
- **Mock** builds a lesson pack from the curriculum and the hand-written question bank, labelled "Sample content" in the UI.
- Any provider error or invalid output falls back to mock after one retry, so a demo never breaks.

## Generation (`ai/prompts.py`, `ai/generator.py`)
- **Prompt:** system rules (stay in scope, cite outcome ids, Kenyan contexts, safety, JSON only) plus `grounding_context()` from the curriculum knowledge base plus the learner's interest, level and language. Prompt version: `lesson-pack-v2` (each section is a step with a drawn picture and a quick check).
- **One call produces a whole lesson pack:** hook, 3–4 sections, real-world example, key points, flashcards, 5 quiz questions, and an SDG 12 link.
- **Reuse first:** the key is `interest|level|language` per sub-strand. Approved packs are served first, then drafts; a new one is generated only when nothing matches. Each serve is logged as `generated` or `reused`.
- **Restricted topics** (G7 3.1, G8 2.3) use a neutral key and are shown to students only after teacher approval.

## Validation (`ai/validator.py`)
- **Errors (rejected):** missing fields, wrong quiz shape, answer index out of range, duplicate options, or outcome ids that don't belong to the sub-strand.
- **Warnings (shown to the teacher):** KICD-excluded terms (e.g. nephron, periodic table), safety terms (e.g. taste, mains), and assessable outcomes the quiz doesn't test.

## Adaptive rules (`backend/app/learning.py`)
- **Mastery is tracked per learning outcome:** first quiz = its score; after that, new = 0.6 × old + 0.4 × latest. A diagnostic question gives a starting estimate of 0.75 if right, 0.25 if wrong.
- **Bands:** EE ≥ 0.8, ME ≥ 0.6, AE ≥ 0.4, otherwise BE (the CBC rubric terms).
- **Level:** foundation if mastery < 0.5, stretch if ≥ 0.8, otherwise core.
- **Recommendation order:** teacher assignment → weakest topic below 0.6 (send to its hard prerequisite first if that is below 0.6, otherwise restudy at foundation level) → topics at 0.6–0.8 to practise → topics the learner said are hard → next unstarted topic.
- **Every recommendation carries its reason in plain language.**

## Limitations
- Mock content is template text. Real personalisation needs an AI key.
- Kiswahili output quality depends on the provider and is untested.
- The question bank (78 items) is hand-written and needs teacher review.
- The mastery weights are reasonable defaults, not tuned on real learners.

## Learner model (rules, explainable)
- Mastery per outcome moves with quizzes (weight 0.4) and with every quick check (weight 0.15, partial credit 1 / 0.5 / 0.25 by attempts).
- Pattern = first-try rate over the last 20 quick checks: below 50% → lessons one level simpler; 85%+ with mastery ≥ 0.7 → stretch.
- Wrong answers are explained from the option chosen (AI-written per-option feedback, validated for length) and lead back to the one step that teaches that outcome.

## Learning companion (agent)
Architecture in docs/AGENT_ARCHITECTURE.md, results in docs/EVALUATION.md. The knowledge state is a recency-weighted Beta distribution per outcome (mastery = mean, confidence from evidence). Teaching approaches are chosen by Thompson sampling over each learner's helped / no-change record (class record as a weak prior). No model is trained on learner data.
