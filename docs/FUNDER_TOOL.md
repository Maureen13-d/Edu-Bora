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

## Honest limits (shown on the page)
- Drop-off is not a transition or completion rate. Pace measures enrolment, while SDG 4.1 is about completion.
- No population or spending data, so the tool says where to look first, not how many children or dollars are involved.
- Deaf learners are absent from all four datasets.
- Two evidence cards (D04 deaf teachers, D06 visual lessons) are marked "source to verify".

## Backend to do (Maureen)
1. **RAG endpoint** `POST /api/funder/brief/{code}`: retrieve cards using BM25 over `title + finding` plus `applies_to` filtering; ask the LLM to write the package, citing card ids only; validate that every cited id exists and every paragraph cites one. If the LLM is unavailable, fall back to the current static package.
2. **Ask the evidence** `POST /api/funder/ask {question}`: retrieve the top 4 cards. If the best BM25 score is below a threshold, reply "Not in our evidence library". Otherwise answer with citations.
3. **Deaf-learner lesson tool** `POST /api/funder/sign-ready {sub_strand_id}`: produce a plain-language, picture-cued version of a curriculum lesson. Flag science terms from the sub-strand's `content_scope` as "may need a sign; check with Deaf educators". We have no KSL dictionary, so say so in the output.
4. Reuse `app/ai/providers.py` (`get_provider()`) and the validator pattern in `app/ai/validator.py`.
