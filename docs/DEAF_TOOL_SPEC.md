# Spec: sign-ready lesson tool

**Status: built** (2026-11-30) in `backend/app/ai/signready.py`, endpoints in `backend/app/main.py`, screens in `backend/static/app.js`, tests in `tests/test_signready.py`.

A classroom signer is also built (`backend/static/asl.js`). It plays six How2Sign pose clips: Hi, How are you, Are you ready, Thank you, See you in the next step, Take care. The packets are in `backend/static/signing/asl/packets/`. Each clip keeps its own sentence on screen. The label says ASL research, not Kenyan Sign Language, not a reviewed classroom message. The science glossary stays blank. The hands are not attached to photosynthesis or any other science word. License: Duarte et al., How2Sign, CVPR 2021, CC BY-NC 4.0.

## Goal
Many deaf learners read English or Kiswahili as a second language; their first language is sign. The tool turns an existing lesson into a **sign-ready version** (plain language, picture cues, a list of science words that may need a sign) for Deaf educators to work with. It never invents signs and never claims a learning gain (evidence card D06 is expert guidance).

## User flow
1. Teacher opens a lesson in the Resource library and clicks **Make sign-ready version**.
2. The app shows: the plain-language lesson (one idea per sentence, each with an emoji cue and a "draw this" hint), the **key science words** (simple meaning, picture cue, status "Check with Deaf educators: a sign may not exist yet"), and a **printable sign glossary** (word | meaning | picture | agreed sign (video link) | agreed by: last two columns blank).
3. Teacher approves it; it is stored in the library and reused.
4. Students see **Simple + pictures** on that lesson once an approved version exists.

## Backend
- `POST /api/teacher/resources/{id}/sign-ready` → creates a draft resource with `personalisation_key` = `sign_ready|{original key}` and `parent_id` = the lesson id. Reuse it if one already exists.
- `GET /api/student/lesson/{sub_strand_id}`: add `sign_ready_id` when an approved sign-ready version of the served lesson exists.
- **Key words are chosen by code, not the AI:** match the lesson text against words from the sub-strand's `content_scope` and outcome texts (`get_kb().get(id)`), dropping stop words. The AI may add terms only if they appear in the lesson text.
- **AI call:** reuse `app/ai/providers.get_provider()`. Prompt: rewrite each section into sentences of at most 12 words, active voice; pick one emoji per sentence from a fixed list (e.g. ☀️ 🔋 💡 🌍 💧 🔥 🌱 ⚡ 🧲 🧪 🔬 🏠 🚗 🍲); keep outcome ids.
- **Validator** (like `app/ai/validator.py`): every sentence ≤ 15 words; emoji from the list only; outcome ids are a subset of the original lesson's; every key word appears in the source lesson.
- **No-AI fallback:** split sentences at ". ", add the flagged words and the glossary, and label it "Automatic simplification (no AI connected)".

## Frontend
- Library resource page: button **Make sign-ready version**, then the render described above, and a **Print glossary** button using `window.print()` (print styles already exist).
- Lesson page: a **Simple + pictures** button when `sign_ready_id` is present.
- Show the limits on screen: "We have no Kenyan Sign Language dictionary. Signs must come from Deaf educators. This is expert guidance, not a proven effect."

## Tests to add
The validator rejects long sentences and unknown emoji; key words exist in the source; the fallback works with `LLM_PROVIDER=mock`; students never see an unapproved sign-ready version.

## Demo (about 20 s)
Library → G8 Energy (`IS-G8-3.1`) lesson → Make sign-ready version → Print glossary → as Amina, tap **Simple + pictures**.
