# Edu-Bora

A child can sit in class and still be behind the lesson, reading included. A funder looking at country totals cannot see what would reach her, so the money goes to devices and new books.

Edu-Bora is two tools that work as one loop. The map says where to help, and what kind of help to buy. The classroom is that help: a Junior School science lesson at the learner's level.

**Live demo:** [https://edu-bora.fly.dev](https://edu-bora.fly.dev)

The first open after a quiet period can take about a minute. The machine wakes, then loads the demo. Sign in as `amina`, `brian`, or `teacher`. Password `demo1234`. The live demo uses sample lessons on purpose.

## The problem

Many learners are already in school. The lesson in front of them still assumes a step they do not have yet.

A funder has the opposite problem. The public files are country totals. They can show that children leave after primary, and that learning-adjusted years of school are low. They cannot name a school, a county, or a budget. Enrolment pace is not a completion rate. Kenya's out-of-school count and secondary enrolment stop in 2009. Kenya's learning-adjusted years are from 2020. Those are different series.

## The solution

**1. The map (public, no sign-in).** Open [the funder view](https://edu-bora.fly.dev/#funders). The first view is a globe you can drag. Amber is too slow for 2030. Red is going backwards. Pick a country. The brief keeps the year on every number, shows whether secondary enrolment is on pace for 2030, and recommends a package: teach at the right level, and do not buy devices alone. Each recommendation comes from an evidence card. A summary can be written from those cards. If a number is not in that country's data, the check drops it.

Kenya's brief is here: [https://edu-bora.fly.dev/#brief/KEN](https://edu-bora.fly.dev/#brief/KEN). Kenya is not scored. The 2009 count and the 2020 learning figure stay on the page as separate facts.

**2. The classroom (sign-in).** Integrated Science, CBC Grades 7 to 9. A check-in finds the learner's level and sends her back to the missing step. The outcome stays the one the curriculum names. The teacher approves the lesson. The next learner who matches on topic, interest, level, and language gets that same lesson. That reuse is the SDG 12 claim: fewer new AI generations. A literacy gain is not measured yet.

Sensitive topics stay with the teacher. They are not rewritten around a learner's personal life, and a student sees them only after approval.

**3. Deaf learners.** The four files do not count deaf children, so every country brief carries the same caution. In the classroom, a teacher can make a sign-ready version of an approved lesson: shorter sentences, a picture cue, and a glossary. The sign column is left blank. There is no Kenyan Sign Language dictionary here, and the tool does not claim a learning gain. Students see "Simple words + pictures" only after the teacher approves it.

A lesson also shows a signer for a few classroom sentences: Hi, How are you, Are you ready, Thank you, See you in the next step, Take care. The motion is How2Sign, a published American Sign Language research set (CC BY-NC 4.0). The figure is drawn from that clip's own joints. The words under the figure are the words in the clip. The hands are that clip. They are not Kenyan Sign Language, and they are not the sign for the science words.

**4. A look at a Kenyan school roof.** The four files have no school and no coordinates. This copy of the code adds a second list, labeled as a new source, on the Kenya brief only. It is OpenStreetMap, exported by the Humanitarian OpenStreetMap Team on 2 November 2026 (Open Database License): **7,141 named schools**. Type a name, such as Limuru Town Primary School. A satellite photo (Esri World Imagery) is centred on that mapped point. When the photo is sharp, a large bright roof can be seen. A missing sheet, rust, or a sag needs a closer picture. The photo does not show a child, and it does not change Kenya's score. Try it on the [Kenya brief](https://edu-bora.fly.dev/#brief/KEN).

## What the files support

These figures are recomputed from the four hackathon files. The method notes are in `docs/FUNDER_TOOL.md`.

- **79 of 209** countries have recent enough data to score.
- **29** of those 79 lose learners after primary and have learning-adjusted years under 7.
- **85 of 101** enrolment trends are too slow or going backwards for 2030 (70 too slow, 15 backwards). **16** are on pace. Pace is secondary enrolment, not completion.
- The priority of the worst-off countries clusters across land borders (Moran's I **0.90**).
- A random forest was checked by hiding each country's latest secondary enrolment year. It missed that year by **1.85** points on average. The straight line missed by **2.68**. The forest was no better than a simple guess at saying whether enrolment fell, so the globe still uses the straight line.
- Kenya stays unscored. Out of school in **2009: 1,923,965** children, **56.4%** of them girls. Learning-adjusted years in **2020: 8.47**. The years are not mixed.

The classroom covers **26** sub-strands and **121** outcomes. Grade 7 follows the full KICD text. Grades 8 and 9 still need a line-by-line check against the PDF.

## Run it locally

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend
python -m app.seed
uvicorn app.main:app --reload
```

Open http://localhost:8000. Same demo accounts as the live site. On macOS or Linux, activate with `source .venv/bin/activate`.

With no API key, lessons are labelled samples. To use a real model, copy `.env.example` to `.env` and set a provider (`gemini`, `anthropic`, or `openai_compatible`). Restart, then check `/api/health`. If the model fails, the app falls back to the sample.

Rebuild the country numbers from the raw files:

```powershell
pip install -r data-science/requirements.txt
python data-science/src/pipeline.py
python data-science/src/funder_models.py
python -m pytest tests/
```

The raw CSVs are never edited.

## Deployed app

The running demo is on Fly, app name `edu-bora`, region Johannesburg: [https://edu-bora.fly.dev](https://edu-bora.fly.dev). Config is in `fly.toml`. The server starts with sample lessons (`LLM_PROVIDER=mock`). The disk is temporary, so each wake loads the demo again. `render.yaml` is an older host option and is not the live site.

## Repository

```
backend/app/          FastAPI: sign-in, the learning loop, the teacher API
backend/app/ai/       prompts, model providers, checks, reuse, sign-ready lessons
backend/static/       the pages (HTML, CSS, JS)
curriculum/           KICD-derived knowledge base
evidence/             the cards behind each country brief
data-science/         the four raw files, untouched, and the scripts that read them
docs/                 method notes; start with docs/HANDOVER.md
tests/                curriculum and API tests
```

## Team

Blessings Wanjiku, Maureen Mburuga, and Doris Okewu. Repository: [github.com/Maureen13-d/Edu-Bora](https://github.com/Maureen13-d/Edu-Bora).

## Licensing and sources

Code is MIT-licensed (see `LICENSE`). These parts are not:

- `curriculum/` is structured from KICD curriculum designs, © Kenya Institute of Curriculum Development. It is here for educational, non-commercial hackathon use. Do not commit the KICD PDFs.
- `data-science/datasets/raw/` holds the files given by the hackathon. Their original terms apply.
- `backend/static/data/kenya_schools.json` is from OpenStreetMap contributors, via the [Humanitarian OpenStreetMap Team Kenya education facilities](https://data.humdata.org/dataset/hotosm_ken_education_facilities) export of 2 November 2026, under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/). The satellite pictures are requested live from Esri World Imagery (Esri, Maxar, Earthstar Geographics, and the GIS User Community). They are not stored in this repo.
- Avatars in `backend/static/avatars.js` are original drawings. Baloo 2 and Nunito load from Google Fonts (SIL Open Font License).
- `chart.umd.min.js` is Chart.js (MIT). `d3.min.js` is d3 (ISC). `topojson-client.min.js` is topojson-client (ISC). `world-110m.json` comes from Natural Earth through world-atlas (public domain).
