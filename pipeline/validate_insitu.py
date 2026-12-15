"""
Paired validation of the satellite chlorophyll against ARPAE in-situ samples (2025).

For every ARPAE sampling (cell, date) it looks up the satellite value of the same
cell on the same day (optionally within +/- N days), using exactly the extraction
and cleaning of pipeline/features.py (median over the cell box, artefacts above
CHL_MAX_VALID dropped). Chlorophyll is roughly log-normal, so agreement is
measured in log10 space.

Inputs (both gitignored, not redistributed):
  data/raw/validation_2025/chl_romagna_2025.nc   (make ingest-2025)
  data/raw/arpae_insitu_2025.xlsx                (ARPAE - Struttura Oceanografica Daphne)
Cell boxes come from db/init.sql, so no database is needed.

Run from the repository root:  python pipeline/validate_insitu.py [--max-lag-days 1] [--plot]
"""

import argparse
import pathlib
import re

import features
import numpy as np
import pandas as pd

INIT_SQL = "db/init.sql"
INSITU_XLSX = "data/raw/arpae_insitu_2025.xlsx"
INSITU_SHEET = "Dati_2025_500m"
CHL_2025_GLOB = "data/raw/validation_2025/chl_romagna_*.nc"
OUT_CSV = "data/processed/insitu_pairs_2025.csv"
OUT_FIG = "docs/figures/insitu_pairs.png"

_CELL_RE = re.compile(
    r"\('(?P<code>\w+)',\s*'(?P<label>[^']+)',\s*"
    r"ST_GeomFromText\('POLYGON\(\((?P<coords>[^)]+)\)\)'"
)


def parse_cells(sql_text):
    """Read the seeded coastal cells (code, label, bounding box) from init.sql."""
    rows = []
    for i, m in enumerate(_CELL_RE.finditer(sql_text), start=1):
        pts = [tuple(float(v) for v in p.split()) for p in m["coords"].split(",")]
        xs, ys = zip(*pts)
        rows.append({"cell_id": i, "cell_code": m["code"], "label": m["label"],
                     "xmin": min(xs), "xmax": max(xs), "ymin": min(ys), "ymax": max(ys)})
    if not rows:
        raise ValueError("No coastal cells found in the SQL text.")
    return pd.DataFrame(rows)


def load_insitu(path, cells, sheet=INSITU_SHEET):
    """ARPAE samples as (cell_code, ts, chl_insitu); columns are matched by name."""
    raw = pd.read_excel(path, sheet_name=sheet)
    raw.columns = [" ".join(str(c).split()) for c in raw.columns]
    chl_col = next((c for c in raw.columns if c.lower().startswith("chl-a")), None)
    if chl_col is None or "Località" not in raw.columns or "Data" not in raw.columns:
        raise ValueError(f"Unexpected columns in {path}: {list(raw.columns)}")
    df = pd.DataFrame({
        "cell_code": raw["Località"].map(dict(zip(cells["label"], cells["cell_code"]))),
        "ts": pd.to_datetime(raw["Data"]).dt.normalize(),
        "chl_insitu": pd.to_numeric(raw[chl_col], errors="coerce"),
    })
    return df.dropna().reset_index(drop=True)


def pair_samples(sat, insitu, max_lag_days=0):
    """Attach to each in-situ sample the nearest satellite day of the same cell."""
    sat = sat[["cell_code", "ts", "chl"]].rename(columns={"chl": "chl_sat"})
    sat = sat.assign(sat_ts=sat["ts"]).sort_values("ts")
    left = insitu.sort_values("ts")
    paired = pd.merge_asof(left, sat, on="ts", by="cell_code", direction="nearest",
                           tolerance=pd.Timedelta(days=max_lag_days))
    paired = paired.dropna(subset=["chl_sat"]).copy()
    paired["lag_days"] = (paired["sat_ts"] - paired["ts"]).dt.days
    return paired.sort_values(["cell_code", "ts"]).reset_index(drop=True)


def _metrics(g):
    d = np.log10(g["chl_sat"]) - np.log10(g["chl_insitu"])
    enough = len(g) >= 3
    return pd.Series({
        "n": len(g),
        # Spearman = Pearson on the ranks; avoids the scipy import pandas needs otherwise
        "spearman": g["chl_sat"].rank().corr(g["chl_insitu"].rank()) if enough else np.nan,
        "pearson_log": (np.log10(g["chl_sat"]).corr(np.log10(g["chl_insitu"]))
                        if enough else np.nan),
        "bias_ratio": 10 ** d.median(),        # median satellite / in-situ
        "mae_log10": d.abs().mean(),
        "rmse_log10": float(np.sqrt((d ** 2).mean())),
    })


def summarise(paired):
    """Per-cell and pooled agreement metrics (positive values only, for the log)."""
    ok = paired[(paired["chl_sat"] > 0) & (paired["chl_insitu"] > 0)]
    table = ok.groupby("cell_code").apply(_metrics, include_groups=False)
    table.loc["ALL"] = _metrics(ok)
    table["n"] = table["n"].astype(int)
    return table


def plot_pairs(paired, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(5.5, 5.5))
    for code, g in paired.groupby("cell_code"):
        ax.scatter(g["chl_insitu"], g["chl_sat"], s=22, alpha=0.8, label=code)
    lim = [0.3, max(paired["chl_insitu"].max(), paired["chl_sat"].max()) * 1.2]
    ax.plot(lim, lim, color="grey", lw=1, ls="--", label="1:1")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(lim)
    ax.set_ylim(lim)
    ax.set_xlabel("In-situ chlorophyll-a, ARPAE-Daphne (ug/l)")
    ax.set_ylabel("Satellite chlorophyll, cell median (mg/m^3)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=False, fontsize=8)
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--max-lag-days", type=int, default=0,
                    help="accept the nearest satellite day within this many days (default: same day)")
    ap.add_argument("--plot", action="store_true", help=f"also write {OUT_FIG}")
    args = ap.parse_args()

    cells = parse_cells(pathlib.Path(INIT_SQL).read_text())
    sat = features.clean_chlorophyll(cells, pattern=CHL_2025_GLOB)
    insitu = load_insitu(INSITU_XLSX, cells)
    paired = pair_samples(sat, insitu, args.max_lag_days)

    print(f"\nIn-situ samples: {len(insitu)} | paired with a valid satellite value: {len(paired)}")
    if paired.empty:
        raise SystemExit("No pairs found: check the dates covered by both sources.")
    print(summarise(paired).round(3).to_string())

    pathlib.Path(OUT_CSV).parent.mkdir(parents=True, exist_ok=True)
    paired.to_csv(OUT_CSV, index=False)
    print(f"\nPairs written to {OUT_CSV} (gitignored, contains ARPAE values).")
    if args.plot:
        plot_pairs(paired, OUT_FIG)
        print(f"Figure written to {OUT_FIG}.")


if __name__ == "__main__":
    main()
