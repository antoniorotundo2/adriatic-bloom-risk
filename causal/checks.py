"""
Causal layer: checks that try to break the published results.

  1. Standard errors: the Po discharge is one series shared by all cells and is
     autocorrelated, so errors are also clustered by blocks of time.
  2. One regression per cell: does the effect really vanish away from the delta?
  3. Lag profile, including FUTURE discharge. A cause cannot act backwards, so
     an association with future discharge points to remaining confounding.
  4. Stricter control of season and time.
  5. Causal forest: cross-fitting with a whole year held out, so the first stage
     cannot memorise the discharge of a date from the other cells.

Run from the repository root (after `make features`):  python causal/checks.py
"""

import warnings

import b_fixed_effects
import d_causal_forest
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.model_selection import GroupKFold, KFold, cross_val_predict

warnings.filterwarnings("ignore")

CONTROLS = "doy_sin + doy_cos + wind_speed"
POOLED = f"chl ~ po_k + {CONTROLS} + C(cell_code) + C(year)"


def clustered(formula, data, groups):
    """OLS with standard errors clustered on `groups` (any labels)."""
    return smf.ols(formula, data=data).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(groups)[0]})


def line(label, model, term="po_k"):
    lo, hi = model.conf_int().loc[term]
    print(f"  {label:36s} {model.params[term]:+.2f}  [{lo:+.2f}, {hi:+.2f}]")


def month_of(df):
    return df["ts"].dt.strftime("%Y-%m")


def by_distance(df):
    return df.groupby("cell_code")["dist_po_km"].first().sort_values()


def standard_errors(df):
    print("\n1) Pooled slope (Step B), 95% CI under different error structures")
    line("classical (iid errors)", smf.ols(POOLED, data=df).fit())
    for label, groups in (("clustered by cell (5)", df["cell_code"]),
                          ("clustered by date", df["ts"]),
                          ("clustered by year-month", month_of(df)),
                          ("clustered by year (6)", df["year"])):
        line(label, clustered(POOLED, df, groups))


def per_cell_slopes(df):
    """One regression per cell, nearest to farthest from the Po mouth. Slope in
    mg/m^3 and, from a log10 model, % change, both per +1000 m^3/s."""
    rows = []
    for code, dist in by_distance(df).items():
        g = df[df["cell_code"] == code]
        lin = clustered(f"chl ~ po_k + {CONTROLS} + C(year)", g, month_of(g))
        log = clustered(f"np.log10(chl) ~ po_k + {CONTROLS} + C(year)", g, month_of(g))
        lo, hi = lin.conf_int().loc["po_k"]
        pct, pct_lo, pct_hi = (100 * (10 ** v - 1) for v in
                               (log.params["po_k"], *log.conf_int().loc["po_k"]))
        rows.append({"cell_code": code, "dist_po_km": dist, "slope": lin.params["po_k"],
                     "lo": lo, "hi": hi, "pct": pct, "pct_lo": pct_lo, "pct_hi": pct_hi})
    return pd.DataFrame(rows)


def per_cell(df):
    print("\n2) One regression per cell, nearest to farthest from the Po mouth")
    print("   left: mg/m^3 per +1000 m^3/s; right: % change from a log10 model")
    for r in per_cell_slopes(df).itertuples():
        print(f"  {r.cell_code} ({r.dist_po_km:5.1f} km)  {r.slope:+.2f} [{r.lo:+.2f}, {r.hi:+.2f}]"
              f"   {r.pct:+.0f}% [{r.pct_lo:+.0f}, {r.pct_hi:+.0f}]")


def lag_profile(df):
    print("\n3) Effect by lag in days (negative = discharge measured AFTER the chlorophyll)")
    series = pd.read_csv(b_fixed_effects.FEATURES_CSV, parse_dates=["ts"])
    series = series[["ts", "po_discharge"]].dropna().drop_duplicates("ts").set_index("ts")
    for lag in (-30, -14, -7, 0, 3, 7, 14, 21, 30, 45):
        past = series["po_discharge"].reindex(df["ts"] - pd.Timedelta(days=lag))
        g = df.assign(x=past.to_numpy() / 1000.0).dropna(subset=["x"])
        model = clustered(POOLED.replace("po_k", "x"), g, month_of(g))
        line(f"lag {lag:+d} d (n={len(g)})", model, term="x")

    print("  Past and future discharge in the same regression. The series is")
    print("  autocorrelated, so this is the fairer test: with past discharge held")
    print("  fixed, the future one should add nothing.")
    for lead in (7, 14):
        past = series["po_discharge"].reindex(df["ts"] - pd.Timedelta(days=7))
        future = series["po_discharge"].reindex(df["ts"] + pd.Timedelta(days=lead))
        g = df.assign(x=past.to_numpy() / 1000.0,
                      f=future.to_numpy() / 1000.0).dropna(subset=["x", "f"])
        model = clustered(POOLED.replace("po_k", "x + f"), g, month_of(g))
        line(f"past (+7 d), with future -{lead} d", model, term="x")
        line(f"future (-{lead} d), same model", model, term="f")


def stricter_time_control(df):
    print("\n4) Stricter control of season and time (clustered by year-month)")
    data = df.assign(month=df["ts"].dt.month, ym=month_of(df))
    line("month + year + cell dummies",
         clustered("chl ~ po_k + wind_speed + C(cell_code) + C(year) + C(month)", data, data["ym"]))
    line("year x month + cell dummies",
         clustered("chl ~ po_k + wind_speed + C(cell_code) + C(ym)", data, data["ym"]))


def forest():
    print("\n5) Causal forest")
    df = d_causal_forest.load()
    year = df["ts"].dt.year.to_numpy()
    date = pd.factorize(df["ts"])[0]
    y = df[d_causal_forest.OUTCOME].to_numpy()
    t = df["po_k"].to_numpy()
    w = df[d_causal_forest.CONTROLS].to_numpy()
    x = df[d_causal_forest.HETEROGENEITY].to_numpy()

    print("  Out-of-fold R2 of the discharge model (season, wind, distance, year):")
    xw = np.column_stack([x, w])
    for label, cv, groups in (
            ("random folds (as published)", KFold(3, shuffle=True, random_state=42), None),
            ("folds grouped by date", GroupKFold(3), date),
            ("one year held out", GroupKFold(len(np.unique(year))), year)):
        first_stage = d_causal_forest.build_forest().model_t
        pred = cross_val_predict(first_stage, xw, t, cv=cv, groups=groups)
        print(f"    {label:30s} {1 - np.mean((t - pred) ** 2) / t.var():.2f}")

    dist = by_distance(df)
    at = np.column_stack([dist.to_numpy(), np.full(len(dist), np.median(x[:, 1]))])
    print(f"\n  Effect per cell ({', '.join(dist.index)}), mg/m^3 per +1000 m^3/s:")
    for label, cv, seed, groups in (
            ("as published", 3, 42, None),
            ("another random seed", 3, 1, None),
            ("one year held out", GroupKFold(len(np.unique(year))), 42, year)):
        est = d_causal_forest.build_forest(cv=cv, seed=seed)
        est.fit(y, t, X=x, W=w, groups=groups)
        effects = est.effect(at)
        print(f"    {label:24s} {'  '.join(f'{e:+.2f}' for e in effects)}   mean {effects.mean():+.2f}")


def main():
    df = b_fixed_effects.fit()[0]
    df["year"] = df["year"].astype(int)
    print(f"Rows: {len(df)} cell-days, but only {df['ts'].nunique()} distinct dates "
          "of Po discharge.")
    standard_errors(df)
    per_cell(df)
    lag_profile(df)
    stricter_time_control(df)
    forest()


if __name__ == "__main__":
    main()
