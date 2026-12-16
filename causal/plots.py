"""
Causal layer - figures for the technical report and README.

Regenerates the 5 figures referenced in docs/technical-report.md from the
current data/processed/features.csv. It calls the fit() functions of Steps A-C
and the helpers in checks.py, so the figures match the printed numbers.

  1. System architecture diagram (static redraw of the Mermaid flowchart in
     the main README, for the PDF/Zenodo export where Mermaid doesn't render).
  2. Chlorophyll gradient from the Po delta southward.
  3. Po slope under different specifications and error structures, 95% CI.
  4. Po slope from one regression per cell, 95% CI.
  5. In-situ validation: satellite (2018-2023) vs ARPAE-Daphne in-situ
     (Jan-Sep 2025) median chlorophyll-a per cell.

The causal forest (Step D) is not plotted: see checks.py, item 5.

Run (after `make features`):  python causal/plots.py
"""

import os

import matplotlib

matplotlib.use("Agg")
import a_transparent_estimate as step_a
import b_fixed_effects as step_b
import c_dowhy_estimate as step_c
import checks
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.patches import FancyBboxPatch

FEATURES_CSV = "data/processed/features.csv"
INSITU_XLSX = "data/raw/arpae_insitu_2025.xlsx"
OUT_DIR = "docs/figures"

CELL_LABELS = {
    "cb_05": "Casalborsetti",
    "la_05": "Lido Adriano",
    "ce_05": "Cesenatico",
    "ri_05": "Rimini",
    "ca_05": "Cattolica",
}
CELL_CODES_BY_LABEL = {v: k for k, v in CELL_LABELS.items()}


def _style_ax(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def fig_chlorophyll_gradient():
    df = pd.read_csv(FEATURES_CSV)
    g = df.groupby("cell_code").agg(chl=("chl", "median"), dist_po_km=("dist_po_km", "first"))
    g = g.sort_values("dist_po_km")
    labels = [CELL_LABELS[c] for c in g.index]

    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(labels, g["chl"], color="#2E86AB")
    ax.set_ylabel("Median chlorophyll-a (mg/m³)")
    ax.set_title("Chlorophyll gradient from the Po delta southward (2018-2023)")
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(f"{OUT_DIR}/chlorophyll_gradient.png", dpi=150)
    plt.close(fig)


def fig_insitu_validation():
    """Per-cell median chlorophyll, satellite (2018-2023) next to ARPAE-Daphne
    in-situ (2025). mg/m3 and ug/l are numerically equal, so no unit
    conversion is needed."""
    sat = pd.read_csv(FEATURES_CSV)
    sat_g = sat.groupby("cell_code").agg(chl=("chl", "median"), dist_po_km=("dist_po_km", "first"))

    insitu = pd.read_excel(INSITU_XLSX, sheet_name="Dati_2025_500m")
    insitu.columns = [" ".join(c.split()) for c in insitu.columns]
    insitu["cell_code"] = insitu["Località"].map(CELL_CODES_BY_LABEL)
    insitu_g = insitu.groupby("cell_code")["Chl-a fluorim µg_l"].median()

    g = sat_g.join(insitu_g.rename("chl_insitu")).sort_values("dist_po_km")
    labels = [CELL_LABELS[c] for c in g.index]

    x = np.arange(len(labels))
    width = 0.35
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.bar(x - width / 2, g["chl"], width, label="Satellite, median 2018-2023", color="#2E86AB")
    ax.bar(x + width / 2, g["chl_insitu"], width, label="In-situ ARPAE-Daphne, median Jan-Sep 2025", color="#A23B72")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Median chlorophyll-a (mg/m³ = µg/l)")
    ax.set_title("Po-delta gradient: satellite vs in-situ, independent check")
    ax.legend(fontsize=8)
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(f"{OUT_DIR}/insitu_validation.png", dpi=150)
    plt.close(fig)


def fig_causal_effects():
    """Pooled Po slope across specifications. Step C's CI comes from the
    sensitivity analysis's own standard error, since both operate on the same
    underlying backdoor.linear_regression fit."""
    _, m_naive, m_adj = step_a.fit()
    df_b, _pooled, fe_model, fe_model_clustered = step_b.fit()
    _, _, _, estimate_c, sensitivity_c = step_c.fit()

    rows = []

    def add(name, coef, ci_lo, ci_hi):
        rows.append((name, coef, ci_lo, ci_hi))

    b, (lo, hi) = m_naive.params["po_k"], m_naive.conf_int().loc["po_k"]
    add("Apparent (no controls)", b, lo, hi)

    b, (lo, hi) = m_adj.params["po_k"], m_adj.conf_int().loc["po_k"]
    add("Step A (season, SST)", b, lo, hi)

    eff = estimate_c.value
    se = sensitivity_c.stats["standard_error"]
    add("Step C, DoWhy (season, SST, wind)", eff, eff - 1.96 * se, eff + 1.96 * se)

    b, (lo, hi) = fe_model.params["po_k"], fe_model.conf_int().loc["po_k"]
    add("Step B, fixed effects (classical)", b, lo, hi)

    b, (lo, hi) = fe_model_clustered.params["po_k"], fe_model_clustered.conf_int().loc["po_k"]
    add("Step B, clustered by cell", b, lo, hi)

    month = df_b["ts"].dt.strftime("%Y-%m")
    by_month = checks.clustered(checks.POOLED, df_b, month)
    b, (lo, hi) = by_month.params["po_k"], by_month.conf_int().loc["po_k"]
    add("Step B, clustered by year-month", b, lo, hi)

    strict = checks.clustered("chl ~ po_k + wind_speed + C(cell_code) + C(ym)",
                              df_b.assign(ym=month), month)
    b, (lo, hi) = strict.params["po_k"], strict.conf_int().loc["po_k"]
    add("Year x month effects, clustered", b, lo, hi)

    rows = rows[::-1]  # top-to-bottom reading order in the plot
    names = [r[0] for r in rows]
    coefs = [r[1] for r in rows]
    err_lo = [r[1] - r[2] for r in rows]
    err_hi = [r[3] - r[1] for r in rows]

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    y = range(len(names))
    ax.errorbar(coefs, y, xerr=[err_lo, err_hi], fmt="o", color="#2E86AB",
                ecolor="#2E86AB", capsize=4, markersize=6)
    ax.axvline(0, color="gray", linewidth=1, linestyle="--")
    ax.set_yticks(list(y))
    ax.set_yticklabels(names)
    ax.set_xlabel("Po slope (mg/m³ of chlorophyll per +1000 m³/s)")
    ax.set_title("Po slope by specification and error structure, 95% CI")
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(f"{OUT_DIR}/causal_effects_comparison.png", dpi=150)
    plt.close(fig)


def fig_per_cell_slopes():
    df = step_b.fit()[0]
    df["year"] = df["year"].astype(int)
    cells = checks.per_cell_slopes(df)

    fig, ax = plt.subplots(figsize=(7, 4.5))
    yerr = [cells["slope"] - cells["lo"], cells["hi"] - cells["slope"]]
    ax.errorbar(cells["dist_po_km"], cells["slope"], yerr=yerr, fmt="o",
                color="#A23B72", capsize=4, markersize=6)
    ax.axhline(0, color="gray", linewidth=1, linestyle="--")
    for r in cells.itertuples():
        ax.annotate(CELL_LABELS[r.cell_code], (r.dist_po_km, r.slope),
                    textcoords="offset points", fontsize=8,
                    xytext=(-6, 4) if r.cell_code == "cb_05" else (6, 4),
                    ha="right" if r.cell_code == "cb_05" else "left")
    ax.set_xlim(30, 128)
    ax.set_xlabel("Distance to the Po mouth (km)")
    ax.set_ylabel("Po slope (mg/m³ per +1000 m³/s)")
    ax.set_title("Po slope from one regression per cell, 95% CI")
    _style_ax(ax)
    fig.tight_layout()
    fig.savefig(f"{OUT_DIR}/per_cell_slopes.png", dpi=150)
    plt.close(fig)


def fig_architecture():
    """Static redraw of the Mermaid flowchart in the main README (system
    architecture). Kept in sync by hand if that diagram changes - there are
    only 7 boxes, so this is simpler than round-tripping through a headless
    Mermaid renderer just for a PDF export."""
    # (x, y, label, width, height)
    boxes = {
        "A": (5.5, 10.1, "Public data sources\nCopernicus Marine · ERA5 · GloFAS", 4.6, 0.9),
        "B": (5.5, 8.5, "Feature pipeline\nxarray, pandas", 3.2, 0.9),
        "C": (3.7, 6.6, "Predictive model\nLightGBM + conformal prediction\n(90% interval for chlorophyll)", 5.8, 1.15),
        "D": (3.7, 4.7, "PostGIS\ncoastal cells, stations, predictions", 5.8, 1.0),
        "E": (3.7, 2.9, "FastAPI\n/api/risk · /api/stations · /api/chlorophyll → GeoJSON", 5.8, 0.9),
        "F": (3.7, 1.1, "Leaflet web map\nrisk and chlorophyll by cell", 4.8, 0.9),
        "G": (9.5, 6.6, "Causal layer (causal/)\nA: transparent · B: fixed effects\nC: DoWhy · D: causal forest · checks", 4.8, 1.15),
    }

    fig, ax = plt.subplots(figsize=(9.5, 8))
    ax.set_xlim(0, 12.5)
    ax.set_ylim(0, 11)
    ax.axis("off")

    for x, y, label, w, h in boxes.values():
        box = FancyBboxPatch((x - w / 2, y - h / 2), w, h,
                              boxstyle="round,pad=0.06,rounding_size=0.1",
                              linewidth=1.2, edgecolor="#9370DB", facecolor="#ECECFF")
        ax.add_patch(box)
        ax.text(x, y, label, ha="center", va="center", fontsize=9)

    edges = [("A", "B"), ("B", "C"), ("C", "D"), ("D", "E"), ("E", "F"), ("B", "G")]
    for src, dst in edges:
        xs, ys, _, ws, hs = boxes[src]
        xd, yd, _, _wd, hd = boxes[dst]
        if src == "B" and dst == "G":
            start, end, rad = (xs + ws / 2, ys - 0.1), (xd, yd + hd / 2), -0.25
        else:
            start, end, rad = (xs, ys - hs / 2), (xd, yd + hd / 2), 0
        ax.annotate("", xy=end, xytext=start,
                    arrowprops={"arrowstyle": "-|>", "color": "#333333", "lw": 1.3,
                                "connectionstyle": f"arc3,rad={rad}"})

    fig.tight_layout()
    fig.savefig(f"{OUT_DIR}/architecture_diagram.png", dpi=150)
    plt.close(fig)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    for number, (name, draw) in enumerate((
            ("system architecture", fig_architecture),
            ("chlorophyll gradient", fig_chlorophyll_gradient),
            ("Po slope by specification", fig_causal_effects),
            ("Po slope by cell", fig_per_cell_slopes),
            ("in-situ validation", fig_insitu_validation)), start=1):
        print(f"Figure {number}/5: {name}...")
        draw()

    print(f"\nWrote 5 figures to {OUT_DIR}/")


if __name__ == "__main__":
    main()
