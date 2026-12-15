# Causal layer: effect of the Po discharge on chlorophyll

The predictive model estimates where and when chlorophyll is likely to rise.
This layer asks how much chlorophyll would change if the Po discharge changed,
with season, temperature and wind held fixed.

A variable that predicts well is not necessarily a cause. Season is highly
predictive, but it moves both the Po discharge and chlorophyll and so confounds
the link between them.

## Question

What is the effect of the Po discharge (lagged by 7 days) on chlorophyll-a along
the Romagna coast, once adjusted for the seasonal and meteo-marine confounders?

The 7-day lag reflects transport and biological response time; it is also the
driver the predictive model flags as most informative.

## DAG (causal hypotheses)

```
Confounders (season, SST, wind) --> Po discharge (t-7)   [treatment]
Confounders (season, SST, wind) --> Chlorophyll          [outcome]
Po discharge (t-7) --> Chlorophyll                       [estimated effect]
Stratification (mediator) -- not adjusted (total effect)
```

To estimate the total effect of the Po, the confounders (backdoor paths) are
adjusted and mediators such as stratification are not.

## Method (four steps)

- **Step A, transparent estimate** (`a_transparent_estimate.py`): regression
  with and without controls, to show how much of the apparent link is season.
- **Step B, fixed effects** (`b_fixed_effects.py`): regression with cell and
  year dummies, which absorb time-invariant differences between cells and shocks
  common to all cells in a year.
- **Step C, DoWhy** (`c_dowhy_estimate.py`): explicit DAG, identification,
  estimation and refutation tests.
- **Step D, causal forest** (`d_causal_forest.py`): CausalForestDML (EconML),
  which asks whether the effect varies with distance to the Po mouth and with
  year.

`causal/plots.py` generates the figures below and those in
`docs/technical-report.md`, using each step's fitted model. `make causal` runs it
after Steps A to D.

## Results (2018–2023, 5 coastal cells)

| Analysis | Estimated Po effect |
|---|---|
| Raw correlation (Po t-7 vs chlorophyll) | r = 0.38 |
| Apparent effect (no controls) | +2.69 mg/m³ per +1000 m³/s |
| Adjusted effect: Step A (season, SST) | +2.46 mg/m³ per +1000 m³/s |
| Formal effect: Step C, DoWhy (season, SST, wind) | +2.44 mg/m³ per +1000 m³/s |
| Fixed-effects effect: Step B (season, wind, cell + year dummies) | +2.34 mg/m³ per +1000 m³/s |

Controlling for season and SST reduces the apparent effect by about 9%, so most
of the link is not seasonal. With cell and year fixed effects the estimate is
+2.34, 8% below the pooled estimate with the same controls, and still distinct
from zero. The three average estimates (A, B, C) lie within about 5% of each
other.

![Causal effect estimates across methods (apparent, Step A, Step C, Step B classical and clustered SE), with 95% CI](../docs/figures/causal_effects_comparison.png)

**Clustered standard errors (Step B).** The classical 95% CI assumes independent
errors, but discharge and chlorophyll are autocorrelated within each cell.
Clustering by cell widens the interval from (+2.13, +2.54) to (+1.87, +2.81),
131% wider. The effect stays positive. With only 5 clusters the clustered
interval is itself approximate (asymptotics are unreliable below about 20 to 30
clusters), so it shows that the classical interval is too narrow without giving
a precise replacement.

### Robustness tests (Step C)

| Refuter | Expected | Result |
|---|---|---|
| Placebo (Po replaced with noise) | ~0 | +0.01 |
| Random common cause (fake confounder) | unchanged | +2.44 |
| Random subset (80% of the data) | stable | +2.43 |

**Sensitivity to unobserved confounding.** The refuters do not address a
confounder that was never measured (currents, other river inputs, solar
radiation). Following Cinelli and Hazlett (2020), such a confounder would need
to explain more than 29.8% of the residual variance of both discharge and
chlorophyll to bring the estimate to zero (27.9% to lose significance at the 5%
level). For comparison, a confounder as strong as SST, the strongest one in the
model, would leave +2.34 (95% CI +2.16, +2.52), and one three times as strong
+2.14 (95% CI +1.98, +2.31).

### Heterogeneous effects (Step D, causal forest)

Step D uses the same controls as Step B (season and wind, without SST).

**By distance.** The effect decreases with distance from the Po mouth and is
distinct from zero only in the two cells closest to the delta:

| Cell | Distance to Po | Effect | 90% CI |
|---|---|---|---|
| Casalborsetti | 49 km | +1.74 | (+0.69, +2.79) |
| Lido Adriano | 60 km | +1.14 | (+0.24, +2.03) |
| Cesenatico | 84 km | +0.04 | (−0.27, +0.36) |
| Rimini | 97 km | −0.01 | (−0.14, +0.11) |
| Cattolica | 111 km | −0.07 | (−0.19, +0.05) |

This fits a dilution of the river's influence with distance, but it is a
description of 5 cells and not a general law.

![Spatial heterogeneity: estimated Po effect vs distance to the Po mouth, 90% CI](../docs/figures/spatial_heterogeneity.png)

**By year.** There is no usable trend. Intervals are wide, especially at the
ends of the series (2018: 90% CI −5.46 to +0.87; 2023: −0.69 to +2.42), and only
2022 is clearly distinct from zero. Six yearly points are too few for a causal
forest to say much about change over time, so the data neither support nor rule
out a link to the Adriatic oligotrophication trend.

![Temporal heterogeneity: estimated Po effect by year, 90% CI](../docs/figures/temporal_heterogeneity.png)

No refutation test was run for the causal forest, which makes Step D the most
exploratory of the four analyses.

## Interpretation

With season, temperature and wind held fixed, 1000 m³/s more Po discharge goes
with about +2.3 to +2.5 mg/m³ of chlorophyll seven days later. Over the observed
discharge range (about 460 to 3970 m³/s) this is of the order of 8 to 9 mg/m³,
large compared with the coastal medians. Step D adds that the effect is
concentrated near the delta.

## Limitations

- **Unobserved confounding.** Refuters test robustness to method and data, not
  whether confounders are missing from the dataset. The sensitivity analysis
  above bounds this risk for Step C without removing it.
- **Temporal autocorrelation.** Standard intervals are too narrow for
  autocorrelated series; the point estimates are more reliable than their stated
  precision. For Step B see the clustered standard errors above.
- **Linear form and scale.** Steps A to C are linear, on 5 cells and 6 seasons.
  The results are indicative.
- **SST sampling.** SST comes from the nearest valid pixel within about 15 km of
  each cell (`read_sst` in `pipeline/features.py`), because the nearest pixel is
  masked for 3 of the 5 cells.

The estimates hold under the stated assumptions. They are not a proven causal
effect.
