# Instructions for AI assistants working on Edu-Bora

Two people work on this repo, each possibly with their own AI sessions. To avoid repeating or undoing work:

1. Read `docs/HANDOVER.md` first, then `docs/IMPLEMENTATION_STATUS.md`.
2. Work on a branch, never directly on `main`.
3. Do not change established architecture without recording the reason in `docs/DEVELOPMENT_LOG.md`.
4. Never fabricate data, dataset findings or model results. Hackathon datasets are country-level aggregates; never use them to make claims about individual learners.
5. All generated learning content must cite sub-strand and outcome ids from `curriculum/`. Respect `curriculum/.../annotations/content-policy.json`.
6. Keep API keys in the backend only, read from environment variables.
7. Before ending a session, update IMPLEMENTATION_STATUS, DEVELOPMENT_LOG and HANDOVER.
8. Commit authorship: commits are authored by Maureen (`Maureen13-d <mburugamaureen@gmail.com>`), with the AI assistant credited in a `Co-Authored-By:` line.
9. Avatars and illustrations must be original (see `backend/static/avatars.js`). Never use copyrighted characters (Disney, SpongeBob, etc.).
