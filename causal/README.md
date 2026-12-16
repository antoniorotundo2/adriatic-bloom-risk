# Causal layer: effect of the Po discharge on chlorophyll

The predictive model estimates where and when chlorophyll is likely to rise.
This layer asks how much chlorophyll would change if the Po discharge changed,
with season, temperature and wind held fixed. The data do not settle that
question: the association is positive, but confounding remains (see "Checks").

A variable that predicts well is not necessarily a cause. Season is highly
predictive, but it moves both the Po discharge and chlorophyll and so confounds
the link between them.

## Question

What is the effect of the Po discharge (lagged by 7 days) on chlorophyll-a along
the Romagna coast, once adjusted for the seasonal and meteo-marine confounders?

The 7-day lag stands for transport and biological response time. It was chosen
from the feature ranking of the predictive model on the same data.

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

`causal/checks.py` (`make checks`) stress-tests the results. `causal/plots.py`
generates the figures below and those in `docs/technical-report.md`; `make
causal` runs it after Steps A to D.

## Results (2018-2023, 5 coastal cells)

Slope of chlorophyll on Po discharge, in mg/m³ per +1000 m³/s. The raw
correlation with discharge seven days earlier is r = 0.38.

| Specification and standard errors | Slope | 95% CI |
|---|---|---|
| No controls, classical | +2.69 | +2.51, +2.87 |
| Step A (season, SST), classical | +2.46 | +2.27, +2.65 |
| Step C, DoWhy (season, SST, wind), classical | +2.44 | +2.27, +2.62 |
| Step B (season, wind, cell, year), classical | +2.34 | +2.13, +2.54 |
| Step B, clustered by cell (5) | +2.34 | +1.87, +2.81 |
| Step B, clustered by year-month | +2.34 | +1.27, +3.41 |
| Step B, clustered by year (6) | +2.34 | +1.10, +3.57 |
| Month, year and cell dummies, clustered by year-month | +1.91 | +0.68, +3.15 |
| Year-by-month and cell dummies, clustered by year-month | +1.37 | +0.08, +2.66 |

![Po slope under different specifications and error structures, with 95% CI](../docs/figures/causal_effects_comparison.png)

The classical intervals assume independent observations. All cells share one
discharge series (5,218 cell-days, 1,049 distinct dates) and both series are
autocorrelated, so those intervals are too narrow.

Steps A to C are closely related linear regressions. Their agreement does not
count as independent confirmation.

### By cell

One regression per cell (season, wind, year), errors clustered by year-month,
95% CI:

| Cell | Distance to Po | mg/m³ per +1000 m³/s | % per +1000 m³/s (log model) |
|---|---|---|---|
| Casalborsetti | 49 km | +2.87 (+1.66, +4.09) | +36 (+24, +49) |
| Lido Adriano | 60 km | +2.94 (+1.68, +4.19) | +43 (+30, +57) |
| Cesenatico | 84 km | +2.16 (+1.03, +3.29) | +32 (+19, +47) |
| Rimini | 97 km | +2.02 (+0.83, +3.21) | +35 (+22, +50) |
| Cattolica | 111 km | +1.73 (+0.70, +2.77) | +40 (+25, +58) |

The slope is positive in every cell. In mg/m³ it is larger in the north, where
chlorophyll is higher; relative to the local level it is similar everywhere.

![Po slope by cell against distance to the Po mouth, 95% CI](../docs/figures/per_cell_slopes.png)

## Checks

**Discharge measured after the chlorophyll.** With past (7 days before) and
future (7 days after) discharge in the same regression, the past slope is +2.08
(+1.01, +3.14) and the future one +0.97 (+0.26, +1.68). Discharge cannot act
backwards, so part of the association comes from persistent factors that are not
controlled for.

**Refutation tests (Step C).**

| Refuter | Expected | Result |
|---|---|---|
| Placebo (Po replaced with noise) | ~0 | +0.01 |
| Random common cause (fake confounder) | unchanged | +2.44 |
| Random subset (80% of the data) | stable | +2.43 |

They permute or subsample single days without preserving the time structure, so
passing them says little for these series.

**Sensitivity to unobserved confounding.** Following Cinelli and Hazlett (2020),
an unmeasured confounder would need to explain more than 29.8% of the residual
variance of both discharge and chlorophyll to bring the Step C estimate to zero.
It assumes independent observations too. SST explains little of either variable,
so comparing with SST is a weak yardstick.

**Causal forest (Step D).** The forest had indicated a slope that vanishes south
of the delta. That result is withdrawn. Its first stage predicts discharge with
an out-of-fold R² of 0.80 under random folds and 0.04 when a whole year is held
out: with random folds it learns the discharge of a date from the other cells.

| Cross-fitting | Casalborsetti | Lido Adriano | Cesenatico | Rimini | Cattolica |
|---|---|---|---|---|---|
| Random folds | +1.74 | +1.14 | +0.04 | -0.01 | -0.07 |
| One year held out | +0.82 | +0.49 | +0.33 | +0.29 | +0.28 |

`d_causal_forest.py` still runs the random-fold version, for comparison.

## Interpretation

More Po discharge goes with more chlorophyll seven days later, in all five cells
and in every specification tried. The size of that slope is uncertain (+1.4 to
+2.3 mg/m³ per +1000 m³/s depending on how time is controlled for), and the data
do not identify it as a causal effect. The discharge in the data ranges from 294
to 4482 m³/s.

## Limitations

- **Confounding.** Currents, other river inputs, solar radiation and persistent
  weather patterns are not in the data.
- **One shared series.** All cells see the same discharge, so the information
  comes from how it varies over six seasons, not from the number of rows.
- **Linear form and scale.** Five cells of one or two satellite pixels each.
- **SST sampling.** SST comes from the nearest valid pixel within about 15 km of
  each cell (`read_sst` in `pipeline/features.py`), because the nearest pixel is
  masked for 3 of the 5 cells.
