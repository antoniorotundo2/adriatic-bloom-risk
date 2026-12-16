<h1 align="center"><img src="docs/logo.svg" alt="Adriatic Bloom Risk"></h1>

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.21204038.svg)](https://doi.org/10.5281/zenodo.21204038)
[![CI](https://github.com/antoniorotundo2/adriatic-bloom-risk/actions/workflows/ci.yml/badge.svg)](https://github.com/antoniorotundo2/adriatic-bloom-risk/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A geospatial information system that combines free satellite data and in-situ
monitoring to map the phytoplankton bloom risk along the Romagna coast (northern Adriatic), with an
uncertainty interval on every prediction, and a causal analysis of the
effect of the Po river discharge on chlorophyll.

> **Technical report:** a working-paper writeup of this project (method, results, positioning and limitations) is available at [`docs/technical-report.md`](docs/technical-report.md), and as a citable preprint on Zenodo (DOI above).

![Web map: per-cell bloom risk and real Copernicus chlorophyll along the Romagna coast](docs/webmap.png)

*Interactive web map: model-estimated bloom risk and real Copernicus Marine chlorophyll-a per coastal cell, with the detail panel showing the prediction, its 90% interval and the cell threshold.*

## Architecture

```mermaid
flowchart TD
    A["Public data sources<br/>Copernicus Marine · ERA5 · GloFAS"] --> B["Feature pipeline<br/>xarray, pandas"]
    B --> C["Predictive model<br/>LightGBM + conformal prediction<br/>(point estimate + confidence interval, always together)"]
    C --> D["PostGIS<br/>coastal cells, stations, predictions with native uncertainty"]
    D --> E["FastAPI<br/>/api/risk · /api/stations · /api/chlorophyll → GeoJSON"]
    E --> F["Leaflet web map<br/>colour = risk, hatching = uncertainty"]
    B --> G["Causal layer (causal/)<br/>A: transparent estimate · B: fixed effects<br/>C: DoWhy + refuters · D: causal forest"]
```

## Requirements

### Software
- Docker and Docker Compose
- Python 3.12 for the pipeline and causal layer (`dowhy` does not yet support 3.14); the API image runs 3.14
- A free Copernicus Marine account (chlorophyll, SST)
- A free ECMWF account (ERA5 wind on the CDS, GloFAS Po discharge on the EWDS)

## Configuration

The pipeline downloads data from two services, each with its own credentials.

- **Copernicus Marine**: run `copernicusmarine login` once (interactive).
- **Climate Data Store / Early Warning Data Store**: put your ECMWF token in
  `~/.cdsapirc`:
  ```
  url: https://cds.climate.copernicus.eu/api
  key: <YOUR-TOKEN>
  ```
  The same token works for both stores; the EWDS URL is set inside the script.
  Each dataset licence must be accepted once on its download page.

## Install

```bash
make install
```

Creates a virtualenv in `.venv` and installs the pipeline dependencies.

## Run

### Stack (Docker, recommended)

```bash
make run
```

- Map: http://localhost:8000
- API: http://localhost:8000/api/risk

The database uses `imresamu/postgis:16-3.6`, a multi-arch (amd64 and arm64)
build maintained by Imre Samu, a contributor to the official docker-postgis
project. The official `postgis/postgis` image is amd64-only; this one runs
natively on Apple Silicon.

If the database volume was created with an earlier image (PostGIS 3.6 or older),
run this once after switching, or start from scratch with `make stop-clear`. A
volume created with PostGIS 3.7 cannot be downgraded and has to be recreated.

```bash
docker compose exec db psql -U sit_user -d sit_microalghe \
  -c "REINDEX DATABASE sit_microalghe;" \
  -c "ALTER DATABASE sit_microalghe REFRESH COLLATION VERSION;" \
  -c "SELECT postgis_extensions_upgrade();"
```

The system starts with **demo data** (5 cells along the coast, from the Po mouth
to Cattolica), defined in `db/init.sql`. No real data is needed to see it working.

### Pipeline (real data -> model)

With the stack running:

```bash
make ingest      # download all public data, multi-year (long: CDS/EWDS queue)
make ingest-2025 # 2025 Jan-Sep into data/raw/validation_2025 (for the in-situ comparison)
make validate-insitu # pair satellite chlorophyll with ARPAE samples (needs ingest-2025 and the ARPAE xlsx)
make features    # build the feature table
make train       # train the model, write predictions, replace the demo data
make checks      # stress tests of the model and causal results (needs make features)
make run         # rebuild the API to serve the new predictions
```

### Causal analysis

```bash
make causal      # Steps A to D and the report figures
```

See `causal/README.md` for the DAG, results and assumptions.

## Data availability

Satellite data (Copernicus Marine), ERA5 wind and GloFAS Po discharge are public
and are not stored in the repository; the scripts in `pipeline/` download them.
In-situ chemical-physical data (temperature, transparency, chlorophyll-a) for
the five cells, January-September 2025, was obtained from the ARPAE-Daphne
oceanographic unit under the Italian environmental-information act (D.Lgs.
195/2005) and used for the independent validation in `docs/technical-report.md`
(Section 5). It is **not redistributed** here, per the terms of that grant.
Anyone can request it directly from the ARPAE-Daphne oceanographic unit.

## Development

- `api/` - FastAPI service (serves GeoJSON + the static web map)
- `db/` - PostGIS schema and demo seed data
- `pipeline/` - ingestion, feature engineering, training
- `webmap/` - Leaflet web map (static front-end)
- `causal/` - causal analysis layer
- `tests/` - unit and API tests
- `.github/` - CI (lint + tests)

## Roadmap

- [x] Skeleton: PostGIS, API, web map, demo data
- [x] Real chlorophyll ingestion (Copernicus Marine) + map layer
- [x] Cleaning + drivers (SST, wind, Po discharge) + features
- [x] LightGBM + conformal, derived risk, real predictions on the map
- [x] Multi-year scaling: ingestion and features over several seasons, tested on an unseen year
- [x] Po effect estimate (`causal/`, Steps A to C: transparent regression, fixed effects, DoWhy with refuters)
- [x] Effect heterogeneity (`causal/`, Step D: causal forest); the effect is concentrated near the Po delta, with no temporal trend
- [x] Show the date of the displayed data on the map.
- [x] State in the legend that the cells and grid are a demonstrative simplification (not the real transects).
- [x] Show the data period in the map header

## Positioning and limitations

The methods are not new: gradient boosting, conformal prediction and causal ML
are established and have already been applied to algal blooms. What the project
adds is a fine geographic scale (the Romagna coast rather than the whole
Adriatic), a public system that can be browsed, and a validated interval on every
prediction.

Limits: remote sensing estimates chlorophyll, not species. The northern Adriatic
coastal waters are optically complex (Case-2) and need local calibration; the
2025 ARPAE comparison in the technical report shows the satellite value
overestimating by about a factor of two. Observational causal estimates assume
no unobserved confounding, and the report discusses how far that holds.

## License

Code under the MIT license (see `LICENSE`). Environmental data remains subject to
its original licenses.
