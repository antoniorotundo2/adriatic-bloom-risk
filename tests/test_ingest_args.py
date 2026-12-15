"""Unit tests for the shared ingestion options (month ranges and date windows)."""

import argparse
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))

import ingest_args as a


def test_parse_months_range_and_single():
    assert a.parse_months("4-9") == [4, 5, 6, 7, 8, 9]
    assert a.parse_months("3") == [3]


@pytest.mark.parametrize("bad", ["0-5", "9-4", "1-13"])
def test_parse_months_rejects_invalid(bad):
    with pytest.raises(argparse.ArgumentTypeError):
        a.parse_months(bad)


def test_date_range_matches_original_bloom_season_window():
    assert a.date_range(2021, [4, 5, 6, 7, 8, 9]) == ("2021-04-01", "2021-09-30")


def test_date_range_handles_leap_february_and_full_period():
    assert a.date_range(2024, [1, 2]) == ("2024-01-01", "2024-02-29")
    assert a.date_range(2025, list(range(1, 10))) == ("2025-01-01", "2025-09-30")


def test_parse_args_defaults_and_overrides(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["x"])
    args = a.parse_args([2018], [4, 5], "data/raw")
    assert (args.years, args.months, args.out) == ([2018], [4, 5], "data/raw")

    monkeypatch.setattr(sys, "argv", ["x", "--years", "2025", "--months", "1-9", "--out", "d"])
    args = a.parse_args([2018], [4, 5], "data/raw")
    assert (args.years, args.months, args.out) == ([2025], list(range(1, 10)), "d")
