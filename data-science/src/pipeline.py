"""Edu-Bora data pipeline: raw hackathon CSVs -> cleaned CSVs -> analytics.json.

Run from the repo root:  python data-science/src/pipeline.py

Raw files are never modified. Every number in analytics.json is computed here
from the raw files; nothing is typed in by hand.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "datasets" / "raw"
PROCESSED = ROOT / "datasets" / "processed"
OUTPUTS = ROOT / "outputs"

EAST_AFRICA = ["Kenya", "Uganda", "Tanzania", "Rwanda", "Burundi", "Ethiopia",
               "South Sudan", "Democratic Republic of Congo"]
INCOME_GROUPS = ["Low-income countries", "Lower-middle-income countries",
                 "Upper-middle-income countries", "High-income countries"]

RENAME = {
    "basic_edu_share.csv": {
        "Share of population with no formal education, 1820-2020": "pct_no_formal_edu",
        "Share of population with some formal education, 1820-2020": "pct_some_formal_edu",
    },
    "gender_edu_gap.csv": {
        "Combined gross enrolment ratio for tertiary education, female": "tertiary_ger_f",
        "Combined gross enrolment ratio for tertiary education, male": "tertiary_ger_m",
        "Combined total net enrolment rate, secondary, male": "secondary_ner_m",
        "Combined total net enrolment rate, secondary, female": "secondary_ner_f",
        "Combined total net enrolment rate, primary, female": "primary_ner_f",
        "Combined total net enrolment rate, primary, male": "primary_ner_m",
    },
    "learning_adjusted_years.csv": {"Learning-Adjusted Years of School": "lays"},
    "out_of_school_children.csv": {
        "Out-of-school children, adolescents and youth of primary and secondary school age, male (number)": "oosc_m",
        "Out-of-school children, adolescents and youth of primary and secondary school age, female (number)": "oosc_f",
    },
}


def load_clean(name: str) -> pd.DataFrame:
    """Standardise columns and tag each row as country or aggregate."""
    df = pd.read_csv(RAW / name).rename(columns={"Entity": "entity", "Code": "code", "Year": "year"})
    df = df.rename(columns=RENAME[name])
    # Countries have an ISO3 code. Aggregates (regions, income groups, World) have no code
    # or the OWID_WRL code. OWID_KOS (Kosovo) is a country and is kept as one.
    df["is_country"] = df["code"].notna() & (df["code"] != "OWID_WRL")
    return df


def r(x, nd=1):
    return None if pd.isna(x) else round(float(x), nd)


def analysis_out_of_school(o: pd.DataFrame) -> dict:
    keep = o[o["entity"].isin(["World", "Sub-Saharan Africa (WB)"]) & o["year"].between(2000, 2019)].copy()
    keep["total"] = keep["oosc_m"] + keep["oosc_f"]
    wide = keep.pivot(index="year", columns="entity", values=["total", "oosc_f", "oosc_m"]).dropna()
    years = [int(y) for y in wide.index]
    world = wide[("total", "World")]
    ssa = wide[("total", "Sub-Saharan Africa (WB)")]
    first, last = years[0], years[-1]
    share = (ssa / world * 100)
    return {
        "id": "out_of_school",
        "title": "Out-of-school children fell worldwide but rose in Sub-Saharan Africa",
        "source_file": "out_of_school_children.csv",
        "unit": "millions of children, adolescents and youth of primary and secondary school age",
        "series": {
            "years": years,
            "world_total_m": [r(v / 1e6) for v in world],
            "ssa_total_m": [r(v / 1e6) for v in ssa],
            "ssa_girls_m": [r(v / 1e6) for v in wide[("oosc_f", "Sub-Saharan Africa (WB)")]],
            "ssa_boys_m": [r(v / 1e6) for v in wide[("oosc_m", "Sub-Saharan Africa (WB)")]],
            "ssa_share_of_world_pct": [r(v) for v in share],
        },
        "key_figures": {
            "world_change_pct": r((world[last] / world[first] - 1) * 100),
            "ssa_change_pct": r((ssa[last] / ssa[first] - 1) * 100),
            "ssa_share_first_pct": r(share[first]),
            "ssa_share_last_pct": r(share[last]),
            "ssa_girls_minus_boys_last_m": r((wide.loc[last, ("oosc_f", "Sub-Saharan Africa (WB)")]
                                              - wide.loc[last, ("oosc_m", "Sub-Saharan Africa (WB)")]) / 1e6),
            "first_year": first, "last_year": last,
        },
        "limitations": [
            "Counts, not rates: the file has no population denominator, so part of the rise in Sub-Saharan Africa may reflect population growth.",
            "Regional totals are as supplied in the dataset (World Bank regional aggregate), not recomputed from countries.",
            "Latest year is 2019, before COVID-19 school closures.",
        ],
    }


def analysis_lays(l: pd.DataFrame) -> dict:
    piv = l.pivot(index="entity", columns="year", values="lays")
    groups = {g: {str(int(y)): r(piv.loc[g, y], 2) for y in piv.columns if pd.notna(piv.loc[g, y])}
              for g in INCOME_GROUPS + ["Africa"] if g in piv.index}
    ea = {}
    for c in EAST_AFRICA:
        if c in piv.index:
            row = piv.loc[c].dropna()
            ea[c] = {"year": int(row.index.max()), "lays": r(row.iloc[-1], 2)}
    high, low = groups["High-income countries"]["2020"], groups["Low-income countries"]["2020"]
    return {
        "id": "learning_adjusted_years",
        "title": "A child in a low-income country gets about 6.5 fewer years of effective learning",
        "source_file": "learning_adjusted_years.csv",
        "unit": "learning-adjusted years of school (years of schooling adjusted for how much is actually learned)",
        "income_groups": groups,
        "east_africa_latest": dict(sorted(ea.items(), key=lambda kv: -kv[1]["lays"])),
        "key_figures": {
            "high_income_2020": high, "low_income_2020": low,
            "gap_years_2020": r(high - low, 1),
            "africa_2020": groups["Africa"]["2020"],
        },
        "limitations": [
            "Only four years (2010, 2017, 2018, 2020); 2010 covers few countries, so trends are short.",
            "No split by sex or by region within a country.",
            "2020 values may not fully reflect COVID-19 disruption.",
        ],
    }


def analysis_gender(g: pd.DataFrame) -> dict:
    out = {}
    for level in ["primary", "secondary"]:
        f, m = f"{level}_ner_f", f"{level}_ner_m"
        d = g[g["is_country"] & (g["year"] >= 2015)].dropna(subset=[f, m])
        d = d[(d[m] > 0)]
        latest = d.sort_values("year").groupby("entity").tail(1).copy()
        latest["gpi"] = latest[f] / latest[m]
        bands = {
            "girls_disadvantaged": int((latest["gpi"] < 0.97).sum()),
            "near_parity": int(latest["gpi"].between(0.97, 1.03).sum()),
            "boys_disadvantaged": int((latest["gpi"] > 1.03).sum()),
        }
        lowest = latest.nsmallest(8, "gpi")
        highest = latest.nlargest(5, "gpi")
        out[level] = {
            "countries": int(len(latest)),
            "bands": bands,
            "lowest_gpi": [{"country": row.entity, "year": int(row.year), "gpi": r(row.gpi, 2),
                            "girls_ner": r(getattr(row, f)), "boys_ner": r(getattr(row, m))} for row in lowest.itertuples()],
            "highest_gpi": [{"country": row.entity, "year": int(row.year), "gpi": r(row.gpi, 2)} for row in highest.itertuples()],
        }
    return {
        "id": "gender_parity",
        "title": "Gender gaps in enrolment run both ways",
        "source_file": "gender_edu_gap.csv",
        "unit": "gender parity index = girls' net enrolment rate ÷ boys' net enrolment rate (1.00 = parity; 0.97–1.03 treated as parity)",
        "levels": out,
        "limitations": [
            "Uses each country's latest year from 2015 onward, so countries are compared across different years.",
            "Only countries with data since 2015 are included; many low-income countries are missing.",
            "Enrolment measures access, not learning or completion.",
        ],
    }


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    frames = {name: load_clean(name) for name in RENAME}
    for name, df in frames.items():
        df.to_csv(PROCESSED / name, index=False)

    analytics = {
        "generated_by": "data-science/src/pipeline.py",
        "level_of_data": "Country and regional aggregates only. Never used to judge individual learners.",
        "analyses": [
            analysis_out_of_school(frames["out_of_school_children.csv"]),
            analysis_lays(frames["learning_adjusted_years.csv"]),
            analysis_gender(frames["gender_edu_gap.csv"]),
        ],
    }
    (OUTPUTS / "analytics.json").write_text(json.dumps(analytics, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(frames)} processed files and outputs/analytics.json")


if __name__ == "__main__":
    main()
