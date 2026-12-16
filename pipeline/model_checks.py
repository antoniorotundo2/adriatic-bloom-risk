"""
Predictive layer and input data: checks on what the published numbers rest on.

  1. Test-set error against simple baselines, not only next-day persistence.
  2. Coverage of the chlorophyll interval, cell by cell.
  3. Exceedance risk on the test year, and width of the band shown on the map.
  4. Feature importance by split count and by gain.
  5. Range of the Po discharge and number of satellite pixels behind each cell.

Needs data/processed/features.csv and data/raw/, not the database.
Run from the repository root:  python pipeline/model_checks.py
"""

import glob
import pathlib
import warnings

import features
import numpy as np
import pandas as pd
import train_model
import validate_insitu
import xarray as xr

warnings.filterwarnings("ignore")


def baselines(df, hist, test, pred):
    print("\n1) Error on the test year (mg/m^3)")
    by_cell = hist.groupby("cell_code")["chl"].median()
    by_cell_month = hist.groupby(["cell_code", hist["ts"].dt.month])["chl"].median()
    keys = pd.MultiIndex.from_arrays([test["cell_code"], test["ts"].dt.month])
    week_ago = df.groupby(["cell_code", "year"])["chl"].shift(7).loc[test.index]
    for label, guess in (
            ("LightGBM (drivers only)", pred),
            ("cell median of past years", test["cell_code"].map(by_cell)),
            ("cell x month median of past years", by_cell_month.reindex(keys)),
            ("persistence, 1 day", test["chl_lag1"]),
            ("persistence, 7 days", week_ago)):
        error = test["chl"].to_numpy() - np.asarray(guess, dtype=float)
        error = error[~np.isnan(error)]
        print(f"  {label:36s} MAE {np.abs(error).mean():.2f}   "
              f"RMSE {np.sqrt((error ** 2).mean()):.2f}")


def coverage(test, pred, q):
    print(f"\n2) Coverage of the nominal 90% interval (half-width {q:.2f} mg/m^3)")
    hit = pd.Series(np.abs(test["chl"].to_numpy() - pred) <= q, index=test.index)
    for code, g in test.groupby("cell_code"):
        print(f"  {code}: {hit.loc[g.index].mean():.0%}   median chlorophyll {g['chl'].median():.2f}")


def risk(df, test, pred, resid, q):
    print("\n3) Exceedance risk on the test year")
    threshold = df.groupby("cell_code")["chl"].quantile(0.90)  # as in train_model (all years)
    tau = test["cell_code"].map(threshold).to_numpy()
    observed = (test["chl"].to_numpy() > tau).astype(float)
    prob = np.array([np.mean(p + resid > t) for p, t in zip(pred, tau)])
    print(f"  observed exceedance {observed.mean():.1%}, mean predicted {prob.mean():.1%}")
    print(f"  Brier score {np.mean((prob - observed) ** 2):.3f} "
          f"(always predicting 10%: {np.mean((0.10 - observed) ** 2):.3f})")
    band = np.array([train_model.risk_band(e, max(0.0, p - q), p + q, t)
                     for e, p, t in zip(prob, pred, tau)])
    width = band[:, 1] - band[:, 0]
    print(f"  band shown on the map (heuristic): median width {np.median(width):.2f}, "
          f"{np.mean(width >= 0.5):.0%} of rows at least 0.50 wide")


def importance(train):
    print("\n4) Feature importance, % of total")
    for kind in ("split", "gain"):
        model = train_model.build_model().set_params(importance_type=kind)
        model.fit(train[train_model.DRIVER_FEATURES], train["chl"])
        share = pd.Series(model.feature_importances_, index=train_model.DRIVER_FEATURES)
        share = (100 * share / share.sum()).sort_values(ascending=False)
        print(f"  {kind:5s}: " + ", ".join(f"{n} {v:.0f}" for n, v in share.items()))


def inputs(df):
    print("\n5) Input data")
    for col in ("po_discharge", "po_discharge_lag7"):
        print(f"  {col}: {df[col].min():.0f} to {df[col].max():.0f} m^3/s")
    files = sorted(glob.glob(features.CHL_GLOB))
    if not files:
        print("  (no chlorophyll files: pixel count skipped)")
        return
    cells = validate_insitu.parse_cells(pathlib.Path(validate_insitu.INIT_SQL).read_text())
    ds = xr.open_dataset(files[-1])
    print(f"  satellite pixels per cell and day ({pathlib.Path(files[-1]).name}):")
    for _, c in cells.iterrows():
        box = ds["CHL"].where((ds.longitude >= c.xmin) & (ds.longitude <= c.xmax) &
                              (ds.latitude >= c.ymin) & (ds.latitude <= c.ymax), drop=True)
        valid = box.notnull().sum(["latitude", "longitude"])
        print(f"    {c.cell_code}: {int(valid.median())}")


def main():
    df = train_model.load()
    train, calib, test = train_model.temporal_split(df)
    model = train_model.build_model()
    model.fit(train[train_model.DRIVER_FEATURES], train["chl"])
    resid = calib["chl"].to_numpy() - model.predict(calib[train_model.DRIVER_FEATURES])
    q = np.quantile(np.abs(resid), train_model.CONF_LEVEL)
    pred = model.predict(test[train_model.DRIVER_FEATURES])

    baselines(df, pd.concat([train, calib]), test, pred)
    coverage(test, pred, q)
    risk(df, test, pred, resid, q)
    importance(train)
    inputs(df)


if __name__ == "__main__":
    main()
