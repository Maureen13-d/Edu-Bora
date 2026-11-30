# Deploy to Render

Partner task for 16:30. The account has to be created by a person. There is no app on `main` or on `feature/curriculum-kb` to deploy yet. Do this the moment `feature/mvp` is merged and the README has a real start command. Do not point Render at the knowledge-base branch and hope.

## Account

1. Go to https://render.com and create a free account with the team email you are willing to own after the hackathon.
2. Confirm the email before the 16:30 slot. An unconfirmed account will fail the first deploy and cost the phone test.

I did not create this account. It needs your email and a password, and those should not sit in the repo or in chat.

## Service

One web service, free instance, built from the default branch once the MVP is on it.

Environment, set in Render, never in git:

| Name | Value |
|---|---|
| `LLM_PROVIDER` | `openai_compatible` |
| `OPENROUTER_API_KEY` | the key Maureen creates |
| Model, if the app reads a separate variable | `google/gemma-4-31b-it:free` |

Match the names to whatever `feature/mvp` actually reads. If the README and the Render form disagree, trust the code and fix the README in the same hour.

If the app also needs a database, create the Render Postgres instance before the web service so the URL exists on the first boot. Do not paste that URL into a pull request.

## After the first green deploy

1. Open the live URL on a phone, not only on the laptop that deployed it.
2. Walk Amina, Brian, and the teacher, in that order, on the phone.
3. Confirm the Kenya brief says the out-of-school data is from 2009.
4. Confirm a lesson page shows the outcome id it is teaching.
5. Confirm the page still loads with the phone on a slow connection. If the model call is required for first paint, stop and use the pre-generated lesson. Rate limits are Maureen’s 21:00 concern, and they will also break a phone test at 16:30.

## Second deploy (20:30)

Only after `python -m pytest tests/` is green on the commit you are shipping. Redeploy that commit. Then run the phone pass again. Feature freeze is 22:00. After that, a Render deploy is for a bug fix only.

## What not to do

- Do not commit `.env`, a Render env dump, or the OpenRouter key.
- Do not deploy from a laptop folder that is ahead of GitHub. Render builds the commit, not your unsaved editor.
- Do not put a reuse rate, a clustering claim, or a fresh Kenya out-of-school figure in the deployed copy unless the corresponding check has been run.
