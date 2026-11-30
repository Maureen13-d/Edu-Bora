"""Funder decision models: country table, problem types, pace to 2030, clustering test, priority score.

Run from the repo root after pipeline.py:  python data-science/src/funder_models.py
Needs: pandas, numpy, scikit-learn (for the k-means cross-check only).

Every threshold is a named constant below so judges and teammates can see and change it.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "datasets" / "processed"
OUT = ROOT / "outputs"

RECENT_FROM = 2015          # enrolment data older than this is "too old to score"
DROPOFF_HIGH = 15.0         # points between primary and secondary net enrolment
LAYS_LOW = 7.0              # learning-adjusted years; lower-middle-income average is about 6.9
TARGET_YEAR, TARGET_RATE = 2030, 100.0
NEAR_UNIVERSAL = 95.0
TREND_FROM, TREND_MIN_POINTS, TREND_MIN_SPAN = 2000, 3, 8
TOP_N = 15                  # size of the priority shortlist
WEIGHT_DRAWS = 2000
PERMUTATIONS = 9999
SEED = 2026

TYPES = {
    "leave_and_low_learning": "Children leave and learn little",
    "leave": "Children leave secondary",
    "low_learning": "Children stay but learn little",
    "smaller_gaps": "Smaller gaps",
}


def latest(df, value, min_year=None):
    d = df.dropna(subset=[value])
    if min_year:
        d = d[d["year"] >= min_year]
    return d.sort_values("year").groupby("code").tail(1).set_index("code")[[value, "year"]]


def r(x, nd=1):
    return None if x is None or pd.isna(x) else round(float(x), nd)


def build_country_table() -> pd.DataFrame:
    g = pd.read_csv(PROC / "gender_edu_gap.csv")
    lays = pd.read_csv(PROC / "learning_adjusted_years.csv")
    basic = pd.read_csv(PROC / "basic_edu_share.csv")
    oosc = pd.read_csv(PROC / "out_of_school_children.csv")
    g, lays, basic, oosc = (d[d["is_country"]] for d in (g, lays, basic, oosc))

    g = g.assign(pri=(g.primary_ner_f + g.primary_ner_m) / 2, sec=(g.secondary_ner_f + g.secondary_ner_m) / 2,
                 sec_gpi=g.secondary_ner_f / g.secondary_ner_m.where(g.secondary_ner_m > 0))
    names = pd.concat([d[["code", "entity"]] for d in (g, lays, basic, oosc)]).drop_duplicates("code").set_index("code")

    t = names.rename(columns={"entity": "name"})
    for col, src, val, yr in [("pri", g, "pri", RECENT_FROM), ("sec", g, "sec", RECENT_FROM),
                              ("sec_gpi", g, "sec_gpi", RECENT_FROM)]:
        x = latest(src, val, yr)
        t[col], t[col + "_year"] = x[val], x["year"]
    # latest enrolment of any age, to explain why a country cannot be scored
    any_sec = latest(g, "sec")
    t["sec_latest_any_year"] = any_sec["year"]
    x = latest(lays, "lays")
    t["lays"], t["lays_year"] = x["lays"], x["year"]
    x = basic[basic.year == 2020].set_index("code")
    t["no_schooling_pct"] = x["pct_no_formal_edu"]
    o = oosc.assign(total=oosc.oosc_m + oosc.oosc_f, girls_share=oosc.oosc_f / (oosc.oosc_m + oosc.oosc_f))
    x = latest(o, "total")
    t["out_of_school"], t["out_of_school_year"] = x["total"], x["year"]
    t["out_of_school_girls_share"] = latest(o, "girls_share")["girls_share"]
    t["dropoff"] = t["pri"] - t["sec"]
    t["complete"] = t[["dropoff", "lays", "no_schooling_pct"]].notna().all(axis=1)
    return t


def classify(t: pd.DataFrame) -> pd.DataFrame:
    leave = t["dropoff"] >= DROPOFF_HIGH
    low = t["lays"] < LAYS_LOW
    t["type"] = np.select([leave & low, leave & ~low, ~leave & low], list(TYPES)[:3], "smaller_gaps")
    t.loc[~t["complete"], "type"] = None
    return t


def threshold_sensitivity(t: pd.DataFrame) -> list[dict]:
    c = t[t.complete]
    out = []
    for d in (10, 15, 20):
        for lv in (6.0, 7.0, 8.0):
            leave, low = c.dropoff >= d, c.lays < lv
            out.append({"dropoff_threshold": d, "lays_threshold": lv,
                        "leave_and_low_learning": int((leave & low).sum()), "leave": int((leave & ~low).sum()),
                        "low_learning": int((~leave & low).sum()), "smaller_gaps": int((~leave & ~low).sum())})
    return out


def kmeans_check(t: pd.DataFrame) -> dict:
    c = t[t.complete]
    X = c[["dropoff", "lays"]].to_numpy()
    X = (X - X.mean(0)) / X.std(0)
    k = c["type"].nunique()
    labels = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit_predict(X)
    return {"k": int(k), "adjusted_rand_index": r(adjusted_rand_score(c["type"], labels), 2),
            "note": "Agreement between the simple rule-based types and an unsupervised k-means grouping "
                    "of the same two measures (1 = identical, 0 = chance)."}


def priority(t: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    c = t[t.complete].copy()
    comp = pd.DataFrame({
        "dropoff": c.dropoff.clip(lower=0),
        "learning_gap": c.lays.max() - c.lays,
        "no_schooling": c.no_schooling_pct,
    })
    comp = (comp - comp.min()) / (comp.max() - comp.min())
    t.loc[c.index, "priority_score"] = (comp.mean(axis=1) * 100).round(1)
    t.loc[c.index, "priority_rank"] = t.loc[c.index, "priority_score"].rank(ascending=False, method="min")

    rng = np.random.default_rng(SEED)
    W = rng.dirichlet([1, 1, 1], WEIGHT_DRAWS)
    scores = comp.to_numpy() @ W.T                        # countries x draws
    ranks = (-scores).argsort(0).argsort(0) + 1
    t.loc[c.index, "top_share"] = ((ranks <= TOP_N).mean(1)).round(3)
    t.loc[c.index, "rank_low"] = np.percentile(ranks, 5, axis=1)
    t.loc[c.index, "rank_high"] = np.percentile(ranks, 95, axis=1)
    robust = t.loc[c.index][t.loc[c.index, "top_share"] >= 0.8].sort_values("priority_rank")
    return t, {"components": ["enrolment drop-off", "learning gap (LAYS below best)", "share of adults with no schooling"],
               "weights": "equal (1/3 each); robustness re-ranks under 2,000 random weightings",
               "top_n": TOP_N, "robust_top": robust.index.tolist(),
               "robust_rule": f"in the top {TOP_N} under at least 80% of random weightings"}


def pace(t: pd.DataFrame) -> pd.DataFrame:
    g = pd.read_csv(PROC / "gender_edu_gap.csv")
    g = g[g.is_country & (g.year >= TREND_FROM)].assign(sec=lambda d: (d.secondary_ner_f + d.secondary_ner_m) / 2)
    g = g.dropna(subset=["sec"])
    rows = {}
    for code, d in g.groupby("code"):
        d = d.sort_values("year")
        last = d.iloc[-1]
        rec = {"pace_points": len(d), "pace_first_year": int(d.year.iloc[0]), "pace_last_year": int(last.year),
               "pace_latest": float(last.sec), "pace_series": [[int(y), round(float(v), 1)] for y, v in zip(d.year, d.sec)]}
        span = d.year.iloc[-1] - d.year.iloc[0]
        if last.year < RECENT_FROM:
            rec["pace_status"] = "data_too_old"
        elif last.sec >= NEAR_UNIVERSAL:
            rec["pace_status"] = "near_universal"
        elif len(d) < TREND_MIN_POINTS or span < TREND_MIN_SPAN:
            rec["pace_status"] = "too_little_data"
        else:
            slope = float(np.polyfit(d.year, d.sec, 1)[0])
            needed = (TARGET_RATE - last.sec) / (TARGET_YEAR - last.year)
            rec.update(pace_slope=slope, pace_needed=needed,
                       pace_status="going_backwards" if slope < 0 else "on_pace" if slope >= needed else "too_slow",
                       pace_reach_year=(last.year + (TARGET_RATE - last.sec) / slope) if slope > 0 else None)
        rows[code] = rec
    p = pd.DataFrame.from_dict(rows, orient="index")
    return t.join(p)


def morans_i(values: pd.Series, adjacency: dict, perms: int, rng) -> dict:
    codes = [c for c in values.index if any(n in values.index for n in adjacency.get(c, []))]
    idx = {c: i for i, c in enumerate(codes)}
    n = len(codes)
    W = np.zeros((n, n))
    for c in codes:
        for nb in adjacency.get(c, []):
            if nb in idx:
                W[idx[c], idx[nb]] = 1
    W = W / W.sum(1, keepdims=True)                      # row-standardised
    z = values[codes].to_numpy(float)
    z = z - z.mean()
    I = n / W.sum() * (z @ W @ z) / (z @ z)
    sims = np.empty(perms)
    for k in range(perms):
        zp = rng.permutation(z)
        sims[k] = n / W.sum() * (zp @ W @ zp) / (zp @ zp)
    p = (np.sum(sims >= I) + 1) / (perms + 1)
    # Local Moran (LISA) with conditional permutation, 999 draws per country
    local = {}
    lag = W @ z
    m2 = (z @ z) / n
    for i, c in enumerate(codes):
        Ii = z[i] / m2 * lag[i]
        nbrs = W[i].nonzero()[0]
        others = np.delete(z, i)
        draws = np.array([z[i] / m2 * rng.choice(others, len(nbrs), replace=False).mean() for _ in range(999)])
        pi = (np.sum(draws >= Ii) + 1) / 1000 if Ii >= 0 else (np.sum(draws <= Ii) + 1) / 1000
        quad = ("high-high" if z[i] > 0 and lag[i] > 0 else "low-low" if z[i] < 0 and lag[i] < 0
                else "high-low" if z[i] > 0 else "low-high")
        local[c] = {"cluster": quad if pi < 0.05 else "not significant", "p": round(float(pi), 3)}
    return {"I": round(float(I), 3), "p_value": round(float(p), 4), "countries": n,
            "expected_if_random": round(-1 / (n - 1), 3), "local": local}


def _clean(o):
    """Replace NaN with None so browsers can parse the JSON."""
    if isinstance(o, float) and np.isnan(o):
        return None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o


def main():
    t = classify(build_country_table())
    t, prio = priority(t)
    t = pace(t)
    adjacency = json.loads((OUT / "adjacency.json").read_text())
    rng = np.random.default_rng(SEED)

    clustering = {}
    for key, series, label in [
        ("priority_score", t.loc[t.complete, "priority_score"], "Priority score (79 countries with complete data)"),
        ("lays", t["lays"].dropna(), "Learning-adjusted years of school"),
        ("dropoff", t.loc[t.complete, "dropoff"], "Enrolment drop-off, primary to secondary"),
    ]:
        res = morans_i(series, adjacency, PERMUTATIONS, rng)
        res["label"] = label
        res["clustered"] = res["p_value"] < 0.05 and res["I"] > 0
        clustering[key] = res
    for c, v in clustering["priority_score"]["local"].items():
        t.loc[c, "hotspot"] = v["cluster"]

    # ----- country records for the dashboard -----
    countries = []
    for code, row in t.iterrows():
        if code.startswith("OWID_") and code != "OWID_KOS":
            continue
        typ = row.get("type") if isinstance(row.get("type"), str) else None
        rec = {"code": code, "name": row["name"], "complete": bool(row["complete"]), "type": typ,
               "type_label": TYPES.get(typ) if typ else None,
               "primary_enrolment": r(row.pri), "primary_year": r(row.pri_year, 0),
               "secondary_enrolment": r(row.sec), "secondary_year": r(row.sec_year, 0),
               "dropoff": r(row.dropoff), "secondary_gpi": r(row.sec_gpi, 2),
               "lays": r(row.lays, 2), "lays_year": r(row.lays_year, 0),
               "no_schooling_pct": r(row.no_schooling_pct),
               "out_of_school": r(row.out_of_school, 0), "out_of_school_year": r(row.out_of_school_year, 0),
               "out_of_school_girls_share": r(row.out_of_school_girls_share, 3),
               "priority_score": r(row.get("priority_score")), "priority_rank": r(row.get("priority_rank"), 0),
               "top_share": r(row.get("top_share"), 3),
               "rank_range": [r(row.get("rank_low"), 0), r(row.get("rank_high"), 0)] if row["complete"] else None,
               "hotspot": row.get("hotspot") if isinstance(row.get("hotspot"), str) else None,
               "pace": None, "data_notes": []}
        if pd.notna(row.get("pace_status")):
            rec["pace"] = {"status": row.pace_status, "latest": r(row.pace_latest), "latest_year": int(row.pace_last_year),
                           "points": int(row.pace_points), "first_year": int(row.pace_first_year),
                           "slope": r(row.get("pace_slope"), 2), "needed": r(row.get("pace_needed"), 2),
                           "reach_year": r(row.get("pace_reach_year"), 0), "series": row.pace_series}
        if not row["complete"]:
            if pd.notna(row.get("sec_latest_any_year")) and row.sec_latest_any_year < RECENT_FROM:
                rec["data_notes"].append(f"Latest secondary enrolment is from {int(row.sec_latest_any_year)}: too old to score.")
            missing = [n for n, v in [("enrolment since 2015", row.dropoff), ("learning-adjusted years", row.lays),
                                      ("adult schooling share", row.no_schooling_pct)] if pd.isna(v)]
            if missing:
                rec["data_notes"].append("Missing: " + ", ".join(missing) + ".")
        if pd.notna(row.get("out_of_school_year")) and row.out_of_school_year < RECENT_FROM:
            rec["data_notes"].append(f"Out-of-school figures are from {int(row.out_of_school_year)}: too old to describe today.")
        countries.append(rec)

    complete = t[t.complete]
    paced = t[t.pace_status.isin(["on_pace", "too_slow", "going_backwards"])]
    summary = {
        "generated_by": "data-science/src/funder_models.py",
        "thresholds": {"dropoff_high": DROPOFF_HIGH, "lays_low": LAYS_LOW, "recent_from": RECENT_FROM,
                       "target": f"{TARGET_RATE:.0f}% secondary net enrolment by {TARGET_YEAR}",
                       "trend": f"linear trend since {TREND_FROM}, at least {TREND_MIN_POINTS} points over {TREND_MIN_SPAN}+ years"},
        "types": {k: {"label": v, "count": int((complete.type == k).sum())} for k, v in TYPES.items()},
        "type_sensitivity": threshold_sensitivity(t),
        "kmeans_check": kmeans_check(t),
        "priority": prio,
        "pace": {"assessed": int(len(paced)),
                 "on_pace": int((paced.pace_status == "on_pace").sum()),
                 "too_slow": int((paced.pace_status == "too_slow").sum()),
                 "going_backwards": int((paced.pace_status == "going_backwards").sum()),
                 "near_universal": int((t.pace_status == "near_universal").sum()),
                 "too_little_data": int((t.pace_status == "too_little_data").sum()),
                 "data_too_old": int((t.pace_status == "data_too_old").sum())},
        "clustering": {k: {kk: vv for kk, vv in v.items() if kk != "local"} for k, v in clustering.items()},
        "hotspots": sorted(c for c, v in clustering["priority_score"]["local"].items() if v["cluster"] == "high-high"),
        "counts": {"countries_listed": len(countries), "complete": int(len(complete))},
        "caveats": [
            "Enrolment drop-off compares primary and secondary net enrolment rates in the latest year since 2015. "
            "It is not a transition or completion rate: the datasets do not include those.",
            "The 2030 target here is 100% secondary net enrolment; SDG 4.1 is about completion, which the data cannot measure.",
            "No population or spending data: results say where to look first, not how many children or dollars are involved.",
            "Countries without complete recent data are shown but not scored.",
        ],
    }
    (OUT / "countries.json").write_text(json.dumps(_clean(countries), ensure_ascii=False, allow_nan=False), encoding="utf-8")
    (OUT / "funder_summary.json").write_text(json.dumps(_clean(summary), indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    # The dashboards are static pages: copy their data next to them.
    static = ROOT.parent / "backend" / "static" / "data"
    static.mkdir(parents=True, exist_ok=True)
    for name in ("countries.json", "funder_summary.json"):
        (static / name).write_text((OUT / name).read_text(encoding="utf-8"), encoding="utf-8")
    evidence = ROOT.parent / "evidence" / "evidence_cards.json"
    (static / "evidence_cards.json").write_text(evidence.read_text(encoding="utf-8"), encoding="utf-8")

    print(json.dumps({k: summary[k] for k in ("types", "kmeans_check", "pace", "clustering", "hotspots", "counts")}, indent=1))
    print("robust top:", prio["robust_top"])


if __name__ == "__main__":
    main()
