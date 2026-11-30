"""Prompt construction. The curriculum context is the 'open book' the model must stay inside."""
from __future__ import annotations

import json

PROMPT_VERSION = "lesson-pack-v2"

INTERESTS = {
    "sports": "sports such as football, athletics and the national teams",
    "technology": "technology such as phones, apps, coding and smart devices",
    "music_arts": "music, dance, drawing and performing",
    "farming_nature": "farming, gardening, animals and the outdoors",
    "business": "business such as running a kiosk, selling and saving money",
    "health": "health, the human body and helping people",
    "general": "everyday life in Kenya",
}
LEVELS = {
    "foundation": "Use very simple sentences and short paragraphs. Explain every science word. Build up one idea at a time.",
    "core": "Use clear, age-appropriate language for a 12 to 15 year old.",
    "stretch": "Go a little deeper with an extra 'think about it' challenge, but stay inside the scope.",
}
LANGUAGES = {
    "en": "English",
    "sw": "Kiswahili (keep key scientific terms in English in brackets after the Kiswahili word)",
}

SYSTEM = """You are an experienced Kenyan Integrated Science teacher writing for Junior School (CBC, Grades 7-9).
Rules you must follow:
1. Teach ONLY what is in content_scope, and teach ALL of it: every content_scope item must be explained
   in at least one section, fully enough that a learner could learn it without a teacher (definitions,
   how it works, examples, and how to do any practical safely). Never teach anything in out_of_scope.
2. Every section and every quiz question must target learning outcomes from the list given, by id.
3. Personalise the examples and the hook to the learner's interest. Never change the science itself.
4. Use Kenyan contexts (places, foods, activities) where natural.
5. Follow every safety rule given. Never ask learners to taste, touch or heat chemicals without a teacher.
6. Quiz questions must have exactly 4 options and exactly one correct answer.
7. Teach like a good teacher, not a summary: each section is ONE step that explains ONE idea in plain,
   friendly words ("you"), with a concrete Kenyan example, real facts and numbers from the scope.
   Never write filler such as "in this part we look at" or "your teacher will guide you".
8. Each section has a simple picture (a few short labels the app draws as a diagram) and a quick
   "try it" question with 3 options that checks that step before moving on.
9. Reply with ONE JSON object only, no markdown fences, matching the schema exactly."""

SCHEMA = {
    "title": "string, the lesson title",
    "hook": "string, 2-3 sentences opening the lesson with the learner's interest",
    "sections": [{
        "heading": "string, short step title",
        "body": "string, 60-120 words explaining one idea with a concrete example",
        "outcome_ids": ["outcome id"],
        "picture": {"kind": "flow | parts | compare",
                    "title": "string, short",
                    "items": ["flow: 3-5 steps in order; parts: 3-6 labelled parts (each under 8 words)"],
                    "left": {"title": "compare only", "items": ["2-4 short labels"]},
                    "right": {"title": "compare only", "items": ["2-4 short labels"]}},
        "try_it": {"question": "string", "options": ["3 strings"], "answer_index": "integer 0-2",
                   "explanation": "string, one sentence",
                   "feedback": ["one string per option: for a wrong option, why it is tempting and the one step "
                                "from that answer to the right one (without restarting the topic); '' for the right option"]}}],
    "real_world_example": "string, one worked example from the learner's interest area",
    "key_points": ["string, 4-7 lesson takeaways: one short sentence each, covering every section"],
    "flashcards": [{"front": "string, a term or question", "back": "string, short answer"}],
    "quiz": [{"question": "string", "options": ["4 strings"], "answer_index": "integer 0-3",
              "explanation": "string, why the answer is right", "outcome_id": "outcome id",
              "option_feedback": ["one string per option: for a wrong option, the likely misunderstanding and how to get "
                                  "from it to the right answer; '' for the right option"]}],
    "sdg12_connection": "string or null, one sentence linking to responsible consumption if sdg12_hook is given",
}


def build_messages(context: dict, interest: str, level: str, language: str) -> tuple[str, str]:
    personalised = context["personalisation_allowed"]
    learner = {
        "interest": INTERESTS.get(interest, INTERESTS["general"]) if personalised else "none: use neutral, factual examples",
        "level": LEVELS.get(level, LEVELS["core"]),
        "language": LANGUAGES.get(language, LANGUAGES["en"]),
    }
    user = (
        "Create a lesson pack for this learner.\n\n"
        f"CURRICULUM CONTEXT:\n{json.dumps(context, ensure_ascii=False, indent=1)}\n\n"
        f"LEARNER:\n{json.dumps(learner, ensure_ascii=False, indent=1)}\n\n"
        "Requirements: one section (step) per content_scope item (4-7 sections), each with a picture and a try_it, 4-6 flashcards, exactly 5 quiz questions covering as many "
        "knowledge and skill outcomes as possible.\n\n"
        f"JSON SCHEMA:\n{json.dumps(SCHEMA, indent=1)}"
    )
    return SYSTEM, user
