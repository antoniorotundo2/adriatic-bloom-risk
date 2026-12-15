"""
Unit tests for pipeline/validate_insitu.py: cell parsing from db/init.sql,
satellite/in-situ pairing and the agreement metrics. Synthetic data only, so no
ARPAE file, satellite download or database is needed.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

import validate_insitu as v


def test_parse_cells_reads_seeded_init_sql():
    cells = v.parse_cells((ROOT / "db" / "init.sql").read_text())
    assert list(cells["cell_code"]) == ["cb_05", "la_05", "ce_05", "ri_05", "ca_05"]
    cb = cells.set_index("cell_code").loc["cb_05"]
    assert cb["label"] == "Casalborsetti"
    assert (cb["xmin"], cb["xmax"]) == (12.29, 12.31)
    assert (cb["ymin"], cb["ymax"]) == (44.52, 44.54)


def test_parse_cells_raises_without_cells():
    with pytest.raises(ValueError):
        v.parse_cells("SELECT 1;")


def _sat():
    return pd.DataFrame({
        "cell_code": ["a", "a", "a", "b"],
        "ts": pd.to_datetime(["2025-03-01", "2025-03-02", "2025-03-03", "2025-03-02"]),
        "chl": [1.0, 2.0, 3.0, 10.0],
    })


def _insitu(dates, cell="a"):
    return pd.DataFrame({"cell_code": cell, "ts": pd.to_datetime(dates),
                         "chl_insitu": [1.5] * len(dates)})


def test_pairing_same_day_only_by_default():
    out = v.pair_samples(_sat(), _insitu(["2025-03-02", "2025-03-10"]))
    assert len(out) == 1
    assert out.loc[0, "chl_sat"] == 2.0 and out.loc[0, "lag_days"] == 0


def test_pairing_respects_cell():
    out = v.pair_samples(_sat(), _insitu(["2025-03-02"], cell="b"))
    assert out.loc[0, "chl_sat"] == 10.0


def test_pairing_lag_tolerance_picks_nearest_day():
    out = v.pair_samples(_sat(), _insitu(["2025-03-04"]), max_lag_days=1)
    assert out.loc[0, "chl_sat"] == 3.0 and out.loc[0, "lag_days"] == -1
    assert v.pair_samples(_sat(), _insitu(["2025-03-06"]), max_lag_days=1).empty


def test_summarise_perfect_agreement_and_bias():
    n = 6
    insitu = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    paired = pd.DataFrame({"cell_code": ["a"] * n, "chl_insitu": insitu, "chl_sat": insitu})
    t = v.summarise(paired)
    assert t.loc["a", "spearman"] == pytest.approx(1.0)
    assert t.loc["a", "bias_ratio"] == pytest.approx(1.0)
    assert t.loc["a", "rmse_log10"] == pytest.approx(0.0, abs=1e-12)

    doubled = paired.assign(chl_sat=insitu * 2)
    t2 = v.summarise(doubled)
    assert t2.loc["ALL", "bias_ratio"] == pytest.approx(2.0)
    assert t2.loc["ALL", "n"] == n


def test_summarise_ignores_non_positive_values_and_small_groups():
    paired = pd.DataFrame({"cell_code": ["a", "a", "b"],
                           "chl_insitu": [1.0, 0.0, 2.0],
                           "chl_sat": [1.0, 1.0, 2.0]})
    t = v.summarise(paired)
    assert t.loc["ALL", "n"] == 2
    assert np.isnan(t.loc["a", "spearman"])        # fewer than 3 pairs: no correlation
