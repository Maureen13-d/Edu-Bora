# Dataset Documentation

All four files are country-level aggregates in the Our World in Data export layout (Entity, Code, Year, indicators). The original upstream sources are not stated in the files. **They are never used to make claims about individual learners.**

## Inventory
| File | Rows × cols | Coverage | Indicators |
|---|---|---|---|
| basic_edu_share.csv | 468 × 5 | ~166 countries in 2015 and 2020 only; older years for 8 OECD regions + World | % of adults with no formal education / some formal education (the two sum to 100) |
| gender_edu_gap.csv | 9,228 × 9 | ~207 countries, 1820–2021 (sparse) | Net enrolment, primary and secondary, by sex; gross tertiary enrolment by sex |
| learning_adjusted_years.csv | 637 × 4 | 174 countries + 11 aggregates; 2010, 2017, 2018, 2020 | Learning-adjusted years of school |
| out_of_school_children.csv | 2,580 × 5 | ~180 countries + regions, 1970–2019 | Out-of-school children, adolescents and youth (counts), by sex |

## Cleaning (`data-science/src/pipeline.py`)
- Raw files are never edited. Cleaned copies go to `datasets/processed/`.
- Columns are renamed to short snake_case names.
- `is_country` flag: rows with an ISO code, excluding `OWID_WRL` (World). `OWID_KOS` (Kosovo) is kept as a country. Aggregates have no code.
- Zero enrolment values all date from 1955–1965 or earlier: they are historical estimates, not errors in recent data. Analyses use 2015+ only.
- Gender parity is computed only where the boys' rate is above 0.

## Findings (all computed by the pipeline; see `outputs/analytics.json`)
1. **Out-of-school children** fell 31.5% worldwide between 2000 and 2019 but rose 6.9% in Sub-Saharan Africa. The region's share of the world total grew from 25.5% to 39.8%. In 2019 there were about 6.4 million more out-of-school girls than boys in the region.
2. **Learning-adjusted years of school** in 2020: 10.81 in high-income countries vs 4.31 in low-income countries, a gap of about 6.5 years. Kenya (8.47) is highest in East Africa; South Sudan (2.51) is lowest.
3. **Gender parity** (girls' ÷ boys' net enrolment, latest year 2015+): in primary, 17 of 113 countries disadvantage girls and 8 disadvantage boys. In secondary, 27 of 147 disadvantage girls and 60 disadvantage boys. The lowest secondary parity is Chad (0.48).

## Limitations
- Out-of-school figures are counts with no population denominator, so rates can't be computed. Part of the regional rise may reflect population growth.
- Learning-adjusted years has only four years and no sex split.
- Countries are compared across different latest years. Low-income countries are often missing.
- Not supported by the data: literacy, primary-to-secondary transition, retention or dropout, within-country regions, and anything about learning materials.

## Machine learning
No predictive model was built. With about 150 countries, 2–4 time points and no individual outcomes, no prediction problem would beat a simple baseline, and the brief forbids forcing one.
