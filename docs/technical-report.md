# Adriatic Bloom Risk: a geospatial system for phytoplankton bloom-risk estimation and an analysis of Po river influence on the Romagna coast

**Author:** Antonio Rotundo

**Status:** Independent technical report / working paper (not peer-reviewed).

**Changes from version 1.1.0.** This version adds a comparison with ARPAE-Daphne in-situ samples (January-September 2025). Three results of version 1.1.0 are withdrawn or restated: the spatial pattern obtained with the causal forest is withdrawn; the range around the exceedance probability is no longer presented as an uncertainty interval; the uncertainty of the Po discharge slope was understated, and the slope is no longer read as a causal effect. The observed discharge range and two author names in reference 1 are also corrected.

---

## Abstract

Phytoplankton blooms along the Romagna coast (northern Adriatic Sea) are driven primarily by the nutrient load of the Po river, and their monitoring supports water-quality management. This report presents a reproducible geospatial system that predicts satellite chlorophyll-a from freely available satellite and hydro-meteorological data, derives the probability of exceeding a local bloom threshold, and serves both through a spatial database and a web map. The data cover six seasons (2018–2023) over five demonstrative coastal cells. A gradient-boosting model of the environmental drivers has a lower error than a monthly climatology but a higher one than next-day persistence. Its 90% conformal intervals for chlorophyll cover 84% of the test season; the exceedance probability has no uncertainty interval. Chlorophyll is positively associated with Po discharge seven days earlier in all five cells, by 32 to 43% per +1000 m³/s. The pooled slope is +2.3 mg/m³ per +1000 m³/s after adjusting for season, wind, cell and year, with a 95% interval of +1.3 to +3.4 once errors are clustered by month, and +1.4 with year-by-month effects. Discharge measured after the chlorophyll remains associated with it, so confounding is left and the slope should not be read as a causal effect. An in-situ check against ARPAE-Daphne samples (January-September 2025) shows that the satellite series tracks the sampled variability (Spearman 0.76) but is about twice as high.

**Keywords:** harmful algal blooms; chlorophyll-a; remote sensing; causal inference; conformal prediction; Adriatic Sea; Po river; GIS.

---

## 1. Introduction

Coastal phytoplankton blooms affect water quality, tourism and marine ecosystems. In the northern Adriatic, the dominant driver is the nutrient discharge of the Po river, whose loads exceed those of local rivers by orders of magnitude. Monitoring and, where possible, anticipating high-chlorophyll conditions is therefore of practical interest for regional water and coastal management.

This report describes a system for the Romagna coast with three objectives: (i) to integrate open satellite and reanalysis data into a spatial information system; (ii) to estimate a per-cell bloom risk and to check the predictions on held-out data; and (iii) to ask how much coastal chlorophyll changes when Po discharge changes, once seasonal and meteo-marine confounders are accounted for.

Remote sensing of chlorophyll, machine-learning prediction of blooms and causal machine learning for harmful algal blooms are established in the literature (Section 2). The contribution here is their integration at fine scale on one stretch of coast, with the limits of each result measured.

## 2. Related work

Remote sensing of chlorophyll-a as a proxy for phytoplankton biomass is a mature field, with standard spectral indices [9] and multi-sensor products [2, 10] used for bloom mapping and early warning. A global satellite analysis reports an increase in the extent and frequency of coastal blooms between 2003 and 2020 [1]. Machine-learning prediction of harmful algal blooms is likewise an active area, spanning gradient-boosting ensembles and deep architectures (e.g. CNN-LSTM), and pipelines that turn multi-sensor satellite data into a bloom-risk probability [5].

The northern Adriatic is among the most studied basins for this topic. The Po is documented as the dominant driver of Italian-side blooms; the waters are optically complex (Case-2) near the river influence, complicating satellite retrieval. Seasonal phenology (spring peak, summer decline, mild autumn recovery) is well characterised. For the northern Adriatic, field and satellite time series show a decline in chlorophyll-a, stronger in the area influenced by the Po and consistent with lower phosphate and ammonia concentrations [12], in line with a wider decline reported for low and mid-latitude coastal waters [6]. Causal and explainable machine learning have also reached this field, with causally informed neural networks for harmful algal blooms [4] and explainable models for shellfish toxicity in the Adriatic [3]. Reproducible pipelines with calibrated probabilities, leakage-free evaluation and interactive risk viewers have recently appeared for other coastlines [5].

Against this background, the present work adds: (i) the fine geographic scale (the Romagna transect area specifically); (ii) a system that can be run and browsed, not only a static analysis; and (iii) a prediction interval for chlorophyll in each cell.

## 3. Study area and data

The study area covers the Romagna coast from Casalborsetti (near the Po delta) to Cattolica. For demonstration, the domain is discretised into five coastal cells (Casalborsetti, Lido Adriano, Cesenatico, Rimini, Cattolica); these are simplified square cells, not the official monitoring transects. Data span the bloom seasons (April–September) of 2018–2023.

All data sources are public:

- **Chlorophyll-a:** Copernicus Marine Mediterranean ocean-colour reprocessed product (cmems_obs-oc_med_bgc-plankton_my_l4-gapfree-multi-1km_P1D, variable `CHL`) [10], gap-free multi-sensor, 1 km, daily.
- **Sea surface temperature:** Copernicus Marine Mediterranean SST L4 reprocessed product (`cmems_SST_MED_SST_L4_REP_OBSERVATIONS_010_021`, variable `analysed_sst`) [11], ~0.05°, daily.
- **Wind:** ERA5 single-level 10 m u/v components (Climate Data Store) [7], hourly, aggregated to daily mean wind speed.
- **Po river discharge:** GloFAS historical reanalysis (`cems-glofas-historical`, discharge in the last 24 hours, stored as `dis24` in the 2018-2023 files and as `avg_dis` in the 2025 file after the service renamed the variable; Early Warning Data Store) [8], daily.

In-situ chemical-physical series from ARPAE-Daphne (Struttura Oceanografica Daphne), temperature, transparency and chlorophyll-a at 500 m stations off the five locations, were obtained through the formal environmental-information access procedure (D.Lgs. 195/2005) for January-September 2025, covering all five cells. This period does not overlap the 2018-2023 satellite record used elsewhere in this report, so it is used in two ways (Section 5): as an independent spatial check against the 2018-2023 medians and, after re-ingesting the satellite data for January-September 2025 into a folder kept apart from the training data, as a date-matched pairing of each sample with the satellite value of the same cell and day. With a single season of samples this is a validation, not a calibration.

## 4. Methods

### 4.1 System architecture

The system is containerised (Docker Compose) and comprises a PostgreSQL/PostGIS spatial database, a FastAPI service exposing GeoJSON endpoints, and a Leaflet web map. Ingestion, feature engineering, model training and the causal analysis are Python scripts. Each data source has its own ingestion script, so one can be replaced or added without changing the others.

![System architecture: from public data sources to the served web map, with the causal layer branching off the shared feature pipeline](figures/architecture_diagram.png)

**Figure 1.** System architecture: from public data sources to the served web map, with the causal layer branching off the shared feature pipeline.

### 4.2 Feature engineering

Satellite chlorophyll is cleaned per cell and day by discarding physically implausible values (> 60 mg/m³, satellite artifacts) and aggregating remaining pixels with the median. Each cell box holds only one or two valid 1 km pixels of the gap-filled product. SST (a smooth field) is sampled at the nearest pixel to each cell centroid that is actually valid on almost all days, searched within ~15 km of the centroid, because the literal nearest coordinate falls on a masked (land) pixel for 3 of the 5 cells in this reprocessed product. Wind speed is the daily mean of the nearest pixel, and Po discharge is extracted as the maximum over a box on the lower Po (Pontelagoscuro to delta), which selects the river-channel pixel. Rolling medians (7, 30 days), cyclic day-of-year encodings, and distance to the Po mouth are added. Rolling windows and lags are computed within each season to avoid bridging the winter gap.

### 4.3 Predictive model and risk

Chlorophyll-a is predicted from exogenous drivers only (SST, wind speed, Po discharge and its 7-day lag, month, cyclic day-of-year, distance to the Po mouth), excluding past chlorophyll so that the model does not simply reproduce persistence. A LightGBM regressor is trained with a temporal split: train 2018–2021, calibrate 2022, test on the unseen 2023 season. Split-conformal prediction yields a 90% interval for predicted chlorophyll, with one half-width for all cells, whose coverage is checked on the test season. The model uses drivers of the same day, so it describes conditions and is not a forecast.

A per-cell **risk** is the probability that chlorophyll exceeds the cell's high threshold (local 90th percentile, computed over all six seasons), estimated from the signed calibration residuals. No interval with a stated coverage is attached to this probability. The code also stores a band around it (`risk_lower`, `risk_upper`), which is a heuristic and is not used in this report.

### 4.4 Analysis of the Po discharge

The question is how chlorophyll changes with Po discharge seven days earlier, adjusted for confounders. The 7-day lag was chosen from the feature ranking of the predictive model on these data. **(A)** Ordinary regression with and without season and SST. **(B)** Regression with cell and year dummies, season and wind. **(C)** DoWhy: an explicit DAG (stratification declared as a mediator and not adjusted), back-door adjustment for season, SST and wind, three refutation tests (placebo treatment, random common cause, data subset) and Cinelli and Hazlett's partial-R² sensitivity bound [13]. **(D)** A causal forest (EconML CausalForestDML) to ask whether the slope varies with distance and year. (A), (B) and (C) are closely related linear regressions, so their agreement is not independent confirmation.

Po discharge is a single series shared by all cells and autocorrelated in time: the 5,218 cell-days used in (B) contain only 1,049 distinct dates. Further checks (`causal/checks.py`) therefore cluster the standard errors by blocks of time, fit one regression per cell, add year-by-month effects, and look at discharge measured after the chlorophyll observation, which cannot have caused it.

## 5. Results

**Chlorophyll gradient.** Cleaned per-cell median chlorophyll decreases from the Po delta southward (Casalborsetti ≈ 4.8 → Cattolica ≈ 1.9 mg/m³), consistent with the documented influence of the Po (Figure 2).

![Median chlorophyll-a per coastal cell, ordered by distance from the Po delta](figures/chlorophyll_gradient.png)

**Figure 2.** Median chlorophyll-a per coastal cell (2018–2023), ordered by distance from the Po delta.

**Prediction.** On the unseen 2023 season the model has a lower error than the median of each cell and month in past years (MAE 3.34 vs 3.76 mg/m³) and a higher one than next-day persistence (2.64 mg/m³). Conformal coverage on the test season is 84% against a nominal 90%, between 80% and 90% by cell. The exceedance probability averaged 9.3% on 2023 while the threshold was exceeded on 16.0% of cell-days; its Brier score is 0.100, against 0.138 for a constant 10%. By split count, the leading features are day of year, 7-day-lagged discharge, SST and same-day discharge; by gain they are day of year, same-day discharge, lagged discharge and SST.

**Po discharge and chlorophyll.** The raw correlation is r ≈ 0.38 and the slope without controls +2.69 mg/m³ per +1000 m³/s. Adjusting for season and SST (A) gives +2.46, for season, SST and wind (C) +2.44, and for season, wind, cell and year (B) +2.34. The discharge in the data ranges from 294 to 4,482 m³/s. The classical confidence intervals assume independent observations and are too narrow (Table 1, Figure 3).

**Table 1.** Po discharge slope (mg/m³ of chlorophyll-a per +1000 m³/s).

| Specification and standard errors | Slope | 95% CI |
|---|---|---|
| No controls, classical | +2.69 | +2.51, +2.87 |
| (A) season, SST, classical | +2.46 | +2.27, +2.65 |
| (C) season, SST, wind, classical | +2.44 | +2.27, +2.62 |
| (B) season, wind, cell, year, classical | +2.34 | +2.13, +2.54 |
| (B), clustered by cell (5) | +2.34 | +1.87, +2.81 |
| (B), clustered by year-month | +2.34 | +1.27, +3.41 |
| (B), clustered by year (6) | +2.34 | +1.10, +3.57 |
| Month, year and cell dummies, clustered by year-month | +1.91 | +0.68, +3.15 |
| Year-by-month and cell dummies, clustered by year-month | +1.37 | +0.08, +2.66 |

![Po slope under different specifications and error structures, with 95% CI](figures/causal_effects_comparison.png)

**Figure 3.** Po discharge slope by specification and error structure, with 95% confidence intervals.

**Discharge after the observation.** The slope on lagged discharge is largest at 3 days (+2.59) and falls to +0.35 at 30 days. With past (7 days before) and future (7 days after) discharge in the same regression, the past slope is +2.08 (+1.01, +3.14) and the future one +0.97 (+0.26, +1.68); at 14 days after, the future slope is +1.08 (+0.05, +2.10). Since discharge cannot act backwards, part of the association comes from factors that persist in time and are not controlled for.

**Refutation and sensitivity (C).** Placebo effect +0.01, random common cause +2.44, data subset +2.43. These tests permute or subsample single days without preserving the time structure, so passing them says little here. The partial-R² bound gives a robustness value of 29.8%: an unmeasured confounder would have to explain more than that share of the residual variance of both discharge and chlorophyll to bring the estimate to zero. SST explains little of either, so a comparison with SST is a weak yardstick.

**By cell.** One regression per cell, with season, wind and year, gives a positive slope everywhere (Table 2, Figure 4). In mg/m³ it is larger in the two northern cells, where chlorophyll is higher; relative to the local level it is similar in all five.

**Table 2.** Po discharge slope from one regression per cell, errors clustered by year-month, 95% CI.

| Cell (north to south) | Distance to Po mouth | mg/m³ per +1000 m³/s | % per +1000 m³/s (log model) |
|:--|--:|--:|--:|
| Casalborsetti | 49 km | +2.87 (+1.66, +4.09) | +36 (+24, +49) |
| Lido Adriano | 60 km | +2.94 (+1.68, +4.19) | +43 (+30, +57) |
| Cesenatico | 84 km | +2.16 (+1.03, +3.29) | +32 (+19, +47) |
| Rimini | 97 km | +2.02 (+0.83, +3.21) | +35 (+22, +50) |
| Cattolica | 111 km | +1.73 (+0.70, +2.77) | +40 (+25, +58) |

![Po slope by cell against distance to the Po mouth, 95% CI](figures/per_cell_slopes.png)

**Figure 4.** Po discharge slope from one regression per cell, against distance to the Po mouth.

**Causal forest (D).** The forest had indicated a slope that vanishes south of the delta (+1.74 and +1.14 in the two northern cells, close to zero in the other three). That result is withdrawn. Its first stage predicts discharge from season, wind, distance and year with an out-of-fold R² of 0.80 under random folds and 0.04 when a whole year is held out: with random folds it learns the discharge of a date from the other cells. With a year held out the cell values become +0.82, +0.49, +0.33, +0.29 and +0.28, and their mean (+0.44) is far from the pooled slope. No spatial or yearly heterogeneity is reported from the forest.

**In-situ validation.** The ARPAE-Daphne in-situ series (Section 3), independent of the satellite record in both period (2025 vs 2018-2023) and measurement method (in-situ fluorimetry vs satellite ocean-colour retrieval), reproduces the same qualitative Po-delta gradient: median chlorophyll-a is highest at Casalborsetti and lowest at Cattolica in both series (Figure 5). Lido Adriano and Cesenatico also line up in the same order. Rimini is the exception: the in-situ median (3.61 µg/l) is higher than Cesenatico's, breaking the otherwise monotonic decline that the satellite record shows; with only 24 in-situ samples per cell over a single nine-month window, it is read as sampling noise and not as a revision of the gradient.

![In-situ vs satellite median chlorophyll-a per coastal cell](figures/insitu_validation.png)

**Figure 5.** Median chlorophyll-a per coastal cell: satellite record (2018-2023) vs ARPAE-Daphne in-situ series (January-September 2025), an independent check of the Po-delta gradient.

**Date-matched pairing.** Comparing medians from different years cannot show whether the satellite agrees with the in-situ measurements on the same days, so the satellite ingestion was repeated for January-September 2025 and each ARPAE-Daphne sample was paired with the satellite value of the same cell on the same day. The satellite value is the median over the cell box with the same artefact filter used in the model (values above 60 mg/m³ discarded); 115 of the 120 samples have a valid pair. Agreement is measured on a log10 scale, since chlorophyll is roughly log-normal (mg/m³ and µg/l are numerically equivalent). Table 3 summarises the result.

| Cell (north to south) | n | Spearman | Pearson (log10) | Median ratio, satellite / in-situ |
|:--|--:|--:|--:|--:|
| Casalborsetti | 24 | 0.61 | 0.59 | 2.37 |
| Lido Adriano | 23 | 0.76 | 0.77 | 2.17 |
| Cesenatico | 21 | 0.56 | 0.56 | 1.79 |
| Rimini | 24 | 0.77 | 0.82 | 1.60 |
| Cattolica | 23 | 0.76 | 0.86 | 1.96 |
| All cells | 115 | 0.76 | 0.78 | 1.96 |

**Table 3.** Same-day agreement between satellite and ARPAE-Daphne chlorophyll-a, January-September 2025. Per-sample pairs are not shown, in keeping with the terms of the data grant.

The satellite series tracks the sampled variability: the pooled Spearman correlation is 0.76, and it is positive in all five cells, weakest in Casalborsetti and Cesenatico, and in both parts of the sampling window (0.78 for January-March, n = 25; 0.67 for April-September, n = 90). In absolute terms, however, the satellite overestimates by about a factor of two (median 6.9 mg/m³ against 3.5 µg/l in-situ), with a typical error of a factor of about 2.1 (mean absolute error 0.32 in log10). The offset is not constant: the median ratio falls from 2.8 in the lowest third of in-situ values to 1.9 in the middle and 1.7 in the highest, and the log-log slope of satellite against in-situ is 0.69, so the satellite range is compressed and a single multiplicative correction would not remove it. This is consistent with the upward bias of satellite chlorophyll in near-shore Case-2 waters noted in Section 6, but this analysis cannot separate that bias from the mismatch between a cell of about 2 km and a station 500 m from the coast, or from the measurement uncertainty of fluorimetric chlorophyll.

The 2025 satellite file needs caution. It carries the product version tag `v02QL`, whereas the 2018-2023 files carry `v02`; I have not been able to confirm what the suffix denotes and it may indicate a quick-look release that is not yet fully consolidated. Its April-September median over the coastal strip (east of 12.25°E, 43.9 to 44.6°N) is also higher (2.17 mg/m³) than in any of the six earlier seasons (0.72 to 1.77), so part of the offset above may reflect the product version rather than the retrieval method. In addition, between 28 April and 3 May 2025 the file contains implausible values of up to about 45,000 mg/m³ offshore between Cesenatico and Rimini, which the artefact filter removes. In practice, the satellite series is informative about relative variability and ranking, which is what the cell-local thresholds of the risk rely on, but its absolute values should not be read as in-situ concentrations.

## 6. Discussion and limitations

The association between Po discharge and chlorophyll is positive in every specification tried, but its size is uncertain and it is not identified as a causal effect. Several limitations bound the interpretation.

- **Confounding.** Discharge measured after the observation is still associated with chlorophyll, which points to persistent factors left out of the regressions (currents, other river inputs, solar radiation, or slower weather patterns). The refutation tests do not address this.
- **Temporal dependence.** All cells share one discharge series, and both series are autocorrelated. Intervals clustered by blocks of time are several times wider than the classical ones, and even they rest on few blocks.
- **Scale and form.** Five demonstrative cells of one or two satellite pixels, six seasons, linear specifications.
- **Discharge data.** GloFAS is a model reanalysis; it has not been compared here with gauge measurements on the Po.
- **SST sampling.** SST comes from the nearest valid pixel within ~15 km of each cell and not from the cell itself, because the nearest pixel is masked for 3 of the 5 cells.
- **Satellite retrieval.** Near-shore Case-2 waters tend to bias satellite chlorophyll upward. The ARPAE-Daphne in-situ series (Section 5) confirms this: on the same days the satellite tracks the in-situ variability (Spearman 0.76) but overestimates the absolute level by about a factor of two, more at low concentrations than at high ones. The comparison covers a single season, the 2025 satellite file carries a different product version tag (`v02QL`) from the earlier years, and a cell of about 2 km is compared with a station 500 m from the coast, so the size of the bias is indicative; no calibration has been fitted and absolute chlorophyll values from the satellite series should not be read as in-situ concentrations.
- **Prediction and risk.** The model does worse than next-day persistence, uses drivers of the same day, and its chlorophyll intervals cover 84% against a nominal 90%. The exceedance probability has no uncertainty interval and was too low on the test season.
- **System.** It runs locally on historical data (2018–2023). There is no automatic update and no public deployment, so the map does not show current conditions.

## 7. Conclusions and future work

This report presents a reproducible system that combines open remote-sensing and reanalysis data, a predictive model with intervals for chlorophyll, and an analysis of how chlorophyll relates to Po discharge. The association is positive along the whole stretch of coast studied; its causal size is not established.

**Future work.** A causal design that does not rest on one shared series is needed, for instance one built around floods and droughts, or with more cells differing in their exposure to the river plume. The exceedance probability needs an interval of its own. The date-matched comparison should be repeated with a consolidated 2025 satellite release and with in-situ samples from further seasons. Other steps are to obtain functional-group labels from ARPAE-Daphne and to move the demonstrative grid toward the official transects.

## Data and code availability

Source code: https://github.com/antoniorotundo2/adriatic-bloom-risk (MIT license). Raw data are not redistributed; the satellite and reanalysis sources are reproducible from the ingestion scripts using free Copernicus Marine, Climate Data Store and Early Warning Data Store accounts. The ARPAE-Daphne in-situ series (temperature, transparency, chlorophyll-a; Section 3) was obtained under D.Lgs. 195/2005 from the Struttura Oceanografica Daphne and is not redistributed here, per the terms of that grant (the pairing in Section 5 is reproducible by anyone holding the series, with `make ingest-2025` and `make validate-insitu`; the checks of Section 5 are run by `make checks`); it is available on request directly from ARPAE. Any study or publication using it must credit Arpae - Agenzia regionale per la prevenzione, l'ambiente e l'energia dell'Emilia-Romagna, Struttura Oceanografica Daphne, and a copy of the resulting product must be sent to that office.

## How to cite

Rotundo, A. (2026). Adriatic Bloom Risk: a geospatial system for phytoplankton bloom-risk estimation and an analysis of Po river influence on the Romagna coast. Zenodo. https://doi.org/10.5281/zenodo.21204038

```bibtex
@techreport{rotundo2026adriatic,
  author = {Rotundo, Antonio},
  title  = {Adriatic Bloom Risk: a geospatial system for phytoplankton
            bloom-risk estimation and an analysis of Po river influence
            on the Romagna coast},
  year   = {2026},
  doi    = {10.5281/zenodo.21204038},
  url    = {https://doi.org/10.5281/zenodo.21204038},
  note   = {Zenodo}
}
```

## References

1. Dai, Y., Yang, S., Zhao, D., Hu, C., Xu, W., Anderson, D. M., Li, Y., Song, X.-P., Boyce, D. G., Gibson, L., Zheng, C., Feng, L. (2023). Coastal phytoplankton blooms expand and intensify in the 21st century. *Nature* 615(7951), 280–284. https://doi.org/10.1038/s41586-023-05760-y
2. Caballero, I., Fernández, R., Escalante, O. M., Mamán, L., Navarro, G. (2020). New capabilities of Sentinel-2A/B satellites combined with in situ data for monitoring small harmful algal blooms in complex coastal waters. *Scientific Reports* 10, 8743. https://doi.org/10.1038/s41598-020-65600-1
3. Marzidovšek, M., Francé, J., Podpečan, V., Vadnjal, S., Dolenc, J., Mozetič, P. (2024). Explainable machine learning for predicting diarrhetic shellfish poisoning events in the Adriatic Sea using long-term monitoring data. *Harmful Algae* 139, 102728. https://doi.org/10.1016/j.hal.2024.102728
4. Zarbipour, P., Nikoo, M. R., Akbari, H., Nazari, R., Karimi, M. (2026). Bridging causality and deep learning for harmful algal bloom prediction. *Water Research* 294, 125492. https://doi.org/10.1016/j.watres.2026.125492
5. Alhashemi, A. (2026). REDNET-ML: A Multi-Sensor Machine Learning Pipeline for Harmful Algal Bloom Risk Detection Along the Omani Coast. *arXiv* 2603.04181.
6. Hong, Z., Long, D., Shan, K., Zhang, J.-M., Woolway, R. I., Liu, M., Mann, M. E., Fang, H. (2025). Declining ocean greenness and phytoplankton blooms in low to mid-latitudes under a warming climate. *Science Advances* 11(42), eadx4857. https://doi.org/10.1126/sciadv.adx4857
7. Hersbach, H. et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society* 146(730), 1999–2049. https://doi.org/10.1002/qj.3803
8. Harrigan, S. et al. (2020). GloFAS-ERA5 operational global river discharge reanalysis 1979–present. *Earth System Science Data* 12, 2043–2060. https://doi.org/10.5194/essd-12-2043-2020
9. Mishra, S., Mishra, D. R. (2012). Normalized difference chlorophyll index: a novel model for remote estimation of chlorophyll-a concentration in turbid productive waters. *Remote Sensing of Environment* 117, 394–406. https://doi.org/10.1016/j.rse.2011.10.016
10. Copernicus Marine Service. Mediterranean Sea, Bio-Geo-Chemical, L4, monthly means, daily gapfree and climatology Satellite Observations (1997-ongoing) (OCEANCOLOUR_MED_BGC_L4_MY_009_144). https://doi.org/10.48670/moi-00300
11. Copernicus Marine Service. Mediterranean Sea - High Resolution L4 Sea Surface Temperature Reprocessed (SST_MED_SST_L4_REP_OBSERVATIONS_010_021). https://doi.org/10.48670/moi-00173
12. Mozetič, P., Solidoro, C., Cossarini, G., Socal, G., Precali, R., Francé, J., Bianchi, F., De Vittor, C., Smodlaka, N., Fonda Umani, S. (2010). Recent trends towards oligotrophication of the northern Adriatic: evidence from chlorophyll a time series. *Estuaries and Coasts* 33(2), 362–375. https://doi.org/10.1007/s12237-009-9191-7
13. Cinelli, C., Hazlett, C. (2020). Making sense of sensitivity: extending omitted variable bias. *Journal of the Royal Statistical Society: Series B (Statistical Methodology)* 82(1), 39–67. https://doi.org/10.1111/rssb.12348
