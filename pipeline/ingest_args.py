"""Shared command-line options for the ingestion scripts.

Defaults reproduce the main 2018-2023 bloom-season download. Override them to
fetch other periods into a separate folder, e.g. for the in-situ validation:
  python pipeline/ingest_satellite.py --years 2025 --months 1-9 --out data/raw/validation_2025
"""

import argparse
import calendar


def parse_months(text):
    first, _, last = text.partition("-")
    start, end = int(first), int(last or first)
    if not 1 <= start <= end <= 12:
        raise argparse.ArgumentTypeError(f"invalid month range: {text!r} (use e.g. 4-9)")
    return list(range(start, end + 1))


def parse_args(default_years, default_months, default_out):
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", type=int, nargs="+", default=default_years)
    parser.add_argument("--months", type=parse_months, default=default_months,
                        help="inclusive month range, e.g. 4-9")
    parser.add_argument("--out", default=default_out, help="output directory")
    return parser.parse_args()


def date_range(year, months):
    last = months[-1]
    return (f"{year}-{months[0]:02d}-01",
            f"{year}-{last:02d}-{calendar.monthrange(year, last)[1]:02d}")
