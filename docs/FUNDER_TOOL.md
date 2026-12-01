# Funder View

A public page (no sign-in) that helps a funder or programme officer decide **which countries to help first, and with what**. Open it with `/#funders`; each country brief has a shareable link, `/#brief/NER`.

## What is built (static data, no backend needed)
- **Map** with four layers: problem type, priority score, pace to 2030, and clustering hot spots. Click a country for its brief, or use the search box.
- **Three findings:**
  1. The problems come together.
  2. Almost every country is too slow for 2030.
  3. The worst-off countries sit next to each other.
- **Priority ranking** with rank ranges and a "Robust" badge.
- **Country brief:** headline, indicators with years, priority and robustness, pace chart against the path needed to reach 100% by 2030, a recommended package (learning, access, avoid) built from evidence cards, a deaf-learners section, and caveats. Printable.
- **Kenya schools (separate source):** the Kenya brief can look up a named school from an OpenStreetMap extract and show a satellite photo centred on that point. The list is not one of the four files and is not used in the score. See below.
- **Pipeline:** `data-science/src/funder_models.py` writes `outputs/countries.json` and `outputs/funder_summary.json`, then copies them and `evidence/evidence_cards.json` into `backend/static/data/`.
- **Map data:** `data-science/src/map/build_map_data.js` (Natural Earth 1:110m via world-atlas, public domain) adds ISO3 codes to the country shapes and builds the land-border list.

## Methods
| Step | Method | Key result (current data) |
|---|---|---|
| Country table | Latest value per indicator. Enrolment must be from 2015 onwards; learning-adjusted years and adult no-schooling share from their latest year | 79 of 209 countries complete |
| Problem type | Drop-off ≥ 15 points (primary minus secondary net enrolment) and learning-adjusted years < 7 | 29 leave and learn little, 4 leave, **0 stay but learn little**, 46 smaller gaps |
| Type robustness | 9 threshold combinations; k-means (k = 3) on the same two measures | "Stay but learn little" never above 2; adjusted Rand index 0.54 |
| Pace | Linear trend of secondary net enrolment since 2000 (≥ 3 points over ≥ 8 years); needed pace = (100 − latest) ÷ (2030 − latest year) | Of 101 assessable: 16 on pace, 70 too slow, 15 going backwards; 33 have data too old |
| Priority score | Mean of three min-max scaled measures (drop-off, learning gap, adults with no schooling), scaled 0–100 | Robust top 15 (≥ 80% of 2,000 random weightings): 12 countries |
| Clustering | Global Moran's I with row-standardised land-border weights and 9,999 permutations; local Moran (LISA) with 999 conditional permutations, p < 0.05 | Priority I = 0.90, learning-adjusted years I = 0.78, drop-off I = 0.76, all p < 0.001; 12 hot spots |
| Held-out check | Each country's latest secondary enrolment year is hidden. A straight line on the earlier years is compared with a random forest (depth 5) that may also use learning-adjusted years and the out-of-school sex split from the other files, and only from earlier years. A fall is classified the same way and compared with the majority guess. | Line misses by 2.68 points, forest by 1.85, on 101 countries. The forest does not beat the majority guess on whether enrolment fell (79 of 101 either way). The globe still uses the straight line. |

## Headline figures: where each one comes from
Every figure below is recomputed by `python data-science/src/pipeline.py && python data-science/src/funder_models.py` from the raw CSVs.

| Headline | Value | Table / script | Definition |
|---|---|---|---|
| Too slow or going backwards for 2030 | **85 of 101** (70 too slow, 15 backwards; 16 on pace) | `outputs/funder_summary.json` → `pace` | Countries with secondary net enrolment below 95%, latest year 2015 or later, and a trend from ≥ 3 points over ≥ 8 years since 2000. Pace needed = (100 − latest) ÷ (2030 − latest year). Enrolment is a proxy; SDG 4.1 is completion. |
| ~~94 of 114~~ | superseded | — | The earlier figure also counted countries whose latest data is before 2015 (e.g. Kenya, 2009). Do not use it. |
| Sub-Saharan Africa out-of-school | **+6.9%** (2000→2019); world −31.5% | `outputs/analytics.json` → `out_of_school` | Total out-of-school children, adolescents and youth (counts, male + female), the World Bank SSA aggregate row in `out_of_school_children.csv`. Counts, not rates. |
| Learning gap | **6.5 years** (10.81 vs 4.31, 2020) | `outputs/analytics.json` → `learning_adjusted_years` | High-income vs low-income aggregate rows in `learning_adjusted_years.csv`. |
| Children leave and learn little | **29 of 79** | `funder_summary.json` → `types` | Drop-off ≥ 15 points and learning-adjusted years < 7, for countries with complete recent data. |
| "Stay but don't learn" | **0 of 79** | `funder_summary.json` → `type_sensitivity` | Never more than 2 across nine threshold combinations: where learning is low, children also leave. |
| Worst-off countries cluster | **Moran's I 0.90, p < 0.001** | `funder_summary.json` → `clustering` | Priority score, land-border weights, 9,999 permutations. Confirmed, so "hot spots" may be used. |
| Kenya | **not scored** | `countries.json` → `KEN` | Secondary enrolment and out-of-school series both end in 2009; learning-adjusted years 8.47 (2020) is a separate series. |

## Honest limits (shown on the page)
- Drop-off is not a transition or completion rate. Pace measures enrolment, while SDG 4.1 is about completion.
- No population or spending data, so the tool says where to look first, not how many children or dollars are involved.
- Deaf learners are absent from all four datasets.
- Two evidence cards (D04 deaf teachers, D06 visual lessons) are marked "source to verify".
- Kenya school points are a second list (OpenStreetMap via the Humanitarian OpenStreetMap Team, snapshot 2 November 2026, ODbL). They are not a Ministry register, many schools are missing, and a photo of a roof is not a survey of the building and not a learning result. The points are not used in priority, pace, or problem type.

## Kenya school points (built, Kenya brief only)
`backend/static/data/kenya_schools.json` holds 7,141 named schools (`amenity=school` with a name and a point inside Kenya) from the HOT export of OpenStreetMap education facilities, [HDX `hotosm_ken_education_facilities`](https://data.humdata.org/dataset/hotosm_ken_education_facilities), snapshot 2026-11-02. The extract had 15,111 education features; unnamed points and kindergartens, colleges, and universities were left out. Fields are name, latitude, longitude, county, and sub-county, as mapped, not as an official register.

The photo is an Esri World Imagery export about 250 metres across, centred on the mapped point. Credit the picture to Esri, Maxar, Earthstar Geographics, and the GIS User Community, and the points to OpenStreetMap contributors under the Open Database License. A sharp frame can show a large bright roof. It cannot show a missing sheet, rust, or a sag. It does not show a child.

## AI layer (built: `backend/app/evidence.py`)
- **Retrieval:** BM25 over card title and finding (no embedding model needed for ~20 cards), filtered by the country's problem type. The top 8 recommendations are sent, plus **all** caution cards (what not to fund always appears), and deaf cards stay in their own section.
- **AI country summary** `POST /api/funder/brief/{code}`: the AI may use only the retrieved cards. The validator rejects an item with no citation, a citation of a card that wasn't retrieved, or any number not found in that country's data. One retry, then the summary is assembled from the cards. It is generated **once per country** and cached in `funder_briefs` (reuse = fewer AI calls).
- **Ask the evidence** `POST /api/funder/ask`: top 4 cards by BM25. If the best score is below 2.0, the reply is "not covered by our evidence library" and no AI is called. Otherwise the AI answers in at most 120 words, citing `[E..]` ids; answers citing anything else are dropped and the matching cards are shown instead. Questions are at most 300 characters, and there are 10 per minute per visitor.
- **Tests:** `tests/test_evidence.py` uses a fake AI to check each failure mode offline.

## Deaf learners: sign-ready lessons (built)
The brief's deaf-learners section links to a working tool in the teacher app: see `docs/DEAF_TOOL_SPEC.md` and `backend/app/ai/signready.py`.
