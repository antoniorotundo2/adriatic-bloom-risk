"""
Layer 1 - Chlorophyll-a ingestion (Copernicus Marine), multi-year.

Downloads one file per year (chl_romagna_YYYY.nc). Resumable: years already
downloaded are skipped, so you can interrupt and resume.

Prerequisites: Copernicus Marine account + `copernicusmarine login` (once).
Run:           python pipeline/ingest_satellite.py
Other periods: python pipeline/ingest_satellite.py --years 2025 --months 1-9 --out data/raw/validation_2025
               (a subfolder keeps them out of the main feature table, whose
               glob only reads data/raw/*.nc)
"""

import os

import copernicusmarine
from ingest_args import date_range, parse_args

DATASET_ID = "cmems_obs-oc_med_bgc-plankton_my_l4-gapfree-multi-1km_P1D"
VARIABLE = "CHL"
MIN_LON, MAX_LON = 12.20, 12.90
MIN_LAT, MAX_LAT = 43.90, 44.60

# Default years: edit the range HERE or pass --years. More years = stronger
# model, but longer downloads.
YEARS = [2018, 2019, 2020, 2021, 2022, 2023]
MONTHS = [4, 5, 6, 7, 8, 9]

OUTPUT_DIR = "data/raw"


def main():
    args = parse_args(YEARS, MONTHS, OUTPUT_DIR)
    os.makedirs(args.out, exist_ok=True)
    for year in args.years:
        out = f"chl_romagna_{year}.nc"
        if os.path.exists(os.path.join(args.out, out)):
            print(f"[{year}] already present, skipping.")
            continue
        print(f"[{year}] downloading chlorophyll...")
        start, end = date_range(year, args.months)
        copernicusmarine.subset(
            dataset_id=DATASET_ID, variables=[VARIABLE],
            minimum_longitude=MIN_LON, maximum_longitude=MAX_LON,
            minimum_latitude=MIN_LAT, maximum_latitude=MAX_LAT,
            start_datetime=start, end_datetime=end,
            output_filename=out, output_directory=args.out,
            coordinates_selection_method="outside",
        )
    print("\nDone. Next: python pipeline/ingest_sst.py")


if __name__ == "__main__":
    main()
