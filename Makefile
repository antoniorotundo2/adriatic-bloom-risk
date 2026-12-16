.PHONY: install run stop stop-clear ingest ingest-2025 validate-insitu features train causal checks test

# Create the virtualenv and install the pipeline dependencies
install:
	python3 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -r requirements.txt

# Build and start the stack (PostGIS + API + web map)
run:
	docker compose up --build -d

# Stop the stack
stop:
	docker compose down

# Stop the stack and remove volumes and images
stop-clear:
	docker compose down -v --rmi all

# Download all public data, multi-year (Copernicus Marine, CDS, EWDS)
ingest:
	.venv/bin/python pipeline/ingest_satellite.py
	.venv/bin/python pipeline/ingest_sst.py
	.venv/bin/python pipeline/ingest_wind.py
	.venv/bin/python pipeline/ingest_po_discharge.py

# Download 2025 (Jan-Sep) into a separate folder, to match the in-situ series.
# Kept out of data/raw/ so the main 2018-2023 feature table is unchanged.
ingest-2025:
	.venv/bin/python pipeline/ingest_satellite.py --years 2025 --months 1-9 --out data/raw/validation_2025
	.venv/bin/python pipeline/ingest_sst.py --years 2025 --months 1-9 --out data/raw/validation_2025
	.venv/bin/python pipeline/ingest_wind.py --years 2025 --months 1-9 --out data/raw/validation_2025
	.venv/bin/python pipeline/ingest_po_discharge.py --years 2025 --months 1-9 --out data/raw/validation_2025

# Pair the 2025 satellite chlorophyll with the ARPAE in-situ samples (needs ingest-2025)
validate-insitu:
	.venv/bin/python pipeline/validate_insitu.py

# Build the feature table from the downloaded data
features:
	.venv/bin/python pipeline/features.py

# Train the model and write the predictions to PostGIS
train:
	.venv/bin/python pipeline/train_model.py

# Run the causal analysis (Steps A-D) and regenerate the report figures
causal:
	.venv/bin/python causal/a_transparent_estimate.py
	.venv/bin/python causal/b_fixed_effects.py
	.venv/bin/python causal/c_dowhy_estimate.py
	.venv/bin/python causal/d_causal_forest.py
	.venv/bin/python causal/plots.py

# Stress tests of the model and causal results (needs features; see the script headers)
checks:
	.venv/bin/python pipeline/model_checks.py
	.venv/bin/python causal/checks.py

# Run the test suite
test:
	.venv/bin/python -m pytest tests/ -v
