# Prophet Forecasting, Refinement, and SARIMA Comparison

**Project:** Electricity Demand Forecasting and Energy Consumption Analytics  
**System:** ERCOT (EIA respondent ERCO)  
**Stage:** Prophet validation, diagnostics, controlled refinement, and statistical-model comparison  
**Validation period:** 11 August to 5 October 2026 (56 daily forecast origins, 24 horizons per origin)  
**Status:** Prophet C selected within Prophet family; SARIMA retained as leading statistical validation benchmark

## 1. Executive summary

Prophet was evaluated as an alternative to seasonal naive and SARIMA forecasts of ERCOT hourly electricity demand. The initial Prophet configuration used a **180-day trailing history** and **refitting every seven daily origins**. Its validation MAE was **3,866.02 MW**, with systematic overprediction and compressed daily demand amplitude.

Residual and targeted diagnostics motivated a controlled two-factor refinement: training window (**180 vs 90 days**) and refit frequency (**weekly vs daily**). The best Prophet candidate, **Prophet C (90 days, daily refitting)**, reduced validation MAE to **2,397.42 MW**, a **37.99% improvement** over the original Prophet baseline. Its WAPE fell from **5.49% to 3.41%** and its forecast-minus-actual bias fell from **+2,278.33 MW to +564.79 MW**.

Despite this improvement, the selected **SARIMA(1,0,0)(0,1,1)[24]** achieved a lower validation MAE of **1,592.64 MW** and WAPE of **2.26%**. SARIMA remains the leading statistical model on the reported validation results. Prophet C is frozen as the best *Prophet* configuration, not the overall champion. Held-out test data should remain reserved for final evaluation after model selection.

## 2. Forecasting protocol and model specification

- **Target:** ERCOT hourly electricity demand (reported here in MW, assuming the processed EIA series uses MW).
- **Forecast design:** 24 future hourly targets per daily forecast origin.
- **Validation sample:** 56 origins × 24 horizons = **1,344 forecast errors**.
- **Historical availability:** Fit data restricted to timestamps at or before `origin - settings.PUBLICATION_LAG_HOURS`.
- **Prophet timestamp convention:** timezone-aware UTC demand timestamps converted to UTC-naive `ds` values for fitting and prediction.
- **Initial Prophet model:** additive trend/seasonal/holiday model with daily and weekly seasonality enabled, yearly seasonality disabled, US country holidays enabled, and `changepoint_prior_scale=0.05`.
- **Initial refitting:** every 7 origins, using the latest 180 days of published hourly demand.
- **Metrics:** project `src.evaluation.metrics` with the same MASE scale and peak threshold for compared models.

**Calendar limitation:** UTC-naive seasonality follows UTC hours, not ERCOT's shifting local clock (`America/Chicago`) across daylight-saving transitions. US holidays are also assigned using the dates supplied to Prophet, which may differ from ERCOT local-day boundaries. This is a limitation of the benchmark and should not be silently treated as resolved.

## 3. Initial Prophet validation

| Metric | Baseline result |
|---|---:|
| Origins / predictions | 56 / 1,344 |
| MAE | 3,866.02 MW |
| RMSE | 4,787.04 MW |
| WAPE | 5.49% |
| MASE | 1.5689 |
| Bias, forecast minus actual | +2,278.33 MW |
| Peak MAE | 2,519.48 MW |
| Peak hours assessed | 598 |
| Daily peak MAE | 3,683.21 MW |
| Peak timing hit rate | 98.21% |
| Fitting / total execution time | 49.06 s / 54.52 s |

The model reproduced a recognizable daily demand profile and achieved a high reported peak-timing hit rate. However, its positive bias indicated broad overprediction, and its MASE exceeded one under the project's reference scaling convention.

## 4. Forecast-error and residual diagnostics

**Error convention for diagnostic analyses:** `error = actual - predicted`. Thus, negative errors indicate overprediction. The scorecards' `bias` uses the opposite sign (`predicted - actual`).

### 4.1 Error distribution

- Mean error: **−2,278.33 MW**; median: **−2,471.16 MW**.
- Standard deviation: **4,211.67 MW**.
- Extreme errors: minimum **−17,688.56 MW**, maximum **+7,576.10 MW**.
- The distribution was shifted below zero with a longer negative tail, consistent with systematic overprediction and occasional severe overforecasting.

### 4.2 Error by horizon

Errors varied markedly by target hour rather than increasing monotonically with lead time. The largest horizon MAE occurred at **horizon 8: 5,695.86 MW** (bias **−5,535.36 MW**). The lowest was **horizon 12: 2,443.94 MW**. Mean error changed sign around horizons 14–18, indicating underprediction in part of the daily profile. Since origins occur at a fixed time, horizon and target hour are linked; this pattern suggests hour-of-day calibration issues, not simply long-horizon degradation.

### 4.3 Error by demand level

| Actual-demand quartile | MAE (MW) | Mean error: actual − predicted (MW) | Rows |
|---|---:|---:|---:|
| Q1, lowest | 5,690.32 | −5,599.62 | 336 |
| Q2 | 4,575.70 | −4,455.60 | 336 |
| Q3 | 2,214.55 | −1,610.43 | 336 |
| Q4, highest | 2,983.50 | +2,552.34 | 336 |

The baseline tended to **overpredict low demand** and **underpredict high demand**, consistent with a compressed forecast amplitude.

### 4.4 Deterioration late in validation

The worst five daily origins occurred **1–5 October 2026**. The worst was **4 October**, with MAE **10,091.31 MW** and mean error **−10,091.31 MW**. The matching magnitudes indicate all 24 hourly errors for that origin had the same sign. This suggested a demand-level mismatch, motivating a closer look at trend responsiveness and refit frequency.

## 5. Targeted diagnostic investigations

### 5.1 Daily amplitude

| Statistic | Actual daily range (MW) | Predicted daily range (MW) |
|---|---:|---:|
| Mean | 26,842.38 | 20,969.24 |
| Median | 27,956.50 | 21,038.66 |
| Standard deviation | 4,884.76 | 1,502.86 |

- Mean of per-origin predicted/actual range ratios: **0.836**; median ratio: **0.769**.
- Ratio of the mean ranges: **0.781**, or an average predicted range about **21.9% smaller** than the observed mean range.
- Ratios were not always below one (maximum **2.223**), so amplitude compression was common but not universal.

### 5.2 Error versus refit age

| Origins since refit | MAE (MW) | Mean error (MW) |
|---|---:|---:|
| 0 | 2,985.23 | −1,214.91 |
| 1 | 2,635.22 | −540.59 |
| 2 | 3,635.88 | −2,193.66 |
| 3 | 4,273.57 | −3,182.13 |
| 4 | 4,893.70 | −2,914.41 |
| 5 | 4,536.31 | −2,980.15 |
| 6 | 4,102.21 | −2,922.45 |

Errors were generally larger several days after refitting, but not strictly monotonic. Refit age is confounded with weekday in a daily-origin schedule, so these results suggested, but did not prove, model staleness.

### 5.3 Rapid late-validation demand decline

Between **30 September and 4 October**, observed mean demand fell from **68,142.96 to 54,775.50 MW** (approximately **19.6%**), while baseline predicted mean demand fell from **67,618.56 to 64,866.81 MW** (approximately **4.1%**). The baseline failed to track the decline quickly enough. This could reflect the training window, refit schedule, trend formulation, unmodelled weather, or a combination.

### 5.4 Daily mean bias and error dependence

- **45 of 56 origins (80.36%)** had overpredicted daily mean demand.
- Lag-1 error autocorrelation was positive across all 24 horizons, roughly **0.50–0.87**.
- Horizon-specific Ljung–Box tests through lag 7 returned p-values below 0.05 for all horizons in the displayed output.

These results show substantial remaining temporal structure. With only 56 observations per horizon and multiple tests, p-values are exploratory rather than definitive. Forecast errors across origins should not be treated as fully independent.

## 6. Controlled Prophet refinement

Only **trailing history** and **refit interval** were varied; seasonality, holiday effects, changepoint prior and evaluation protocol were held fixed.

| Configuration | Trailing window | Refit interval | Fits |
|---|---:|---:|---:|
| Baseline | 180 days | 7 origins | 8 |
| Prophet A | 180 days | 1 origin | 56 |
| Prophet B | 90 days | 7 origins | 8 |
| **Prophet C** | **90 days** | **1 origin** | **56** |

### 6.1 Validation scorecards

| Metric | Baseline | Prophet A | Prophet B | **Prophet C** |
|---|---:|---:|---:|---:|
| MAE (MW) | 3,866.02 | 3,425.94 | 3,110.70 | **2,397.42** |
| RMSE (MW) | 4,787.04 | 4,239.27 | 4,001.42 | **3,209.80** |
| WAPE | 5.49% | 4.87% | 4.42% | **3.41%** |
| MASE | 1.569 | 1.390 | 1.262 | **0.973** |
| Bias, forecast − actual (MW) | +2,278.33 | +1,724.18 | +907.07 | **+564.79** |
| Peak MAE (MW) | 2,519.48 | 2,405.57 | 2,876.27 | **2,187.39** |
| Daily peak MAE (MW) | 3,683.21 | 3,785.53 | 3,386.81 | **2,799.23** |
| Peak timing hit rate | 98.21% | 98.21% | 98.21% | 98.21% |
| Total execution time | 54.52 s | 122.56 s | 10.88 s | **55.26 s** |

### 6.2 Improvement over the baseline

Prophet C reduced:

- **MAE by 37.99%** (an absolute reduction of **1,468.60 MW**).
- **RMSE by approximately 32.9%**.
- **WAPE by approximately 2.09 percentage points**.
- **Absolute mean bias by approximately 75.2%**.
- **Peak MAE by approximately 13.2%**.
- **Daily peak MAE by approximately 24.0%**.

Prophet A isolated daily refitting and improved MAE by about **11.4%**; Prophet B isolated a 90-day window and improved MAE by about **19.5%**. Combining both changes delivered the strongest validation result. This supports using a shorter, more frequently updated fit for this period, but does not guarantee superiority in other seasons.

### 6.3 Selection and computational trade-off

**Selected Prophet configuration:** `prophet_C_daily_90d`, chosen by lowest validation MAE. Its 56 fits took **51.50 s** of fitting time and **55.26 s** overall. Prophet B was a faster alternative (**10.88 s** overall) but less accurate (**3,110.70 MW MAE**). The baseline files and all candidate predictions should be retained for reproducibility.

## 7. Comparison with SARIMA and seasonal naive

The selected SARIMA and Prophet C prediction files were checked using pandas: **same origins = True**, **same horizons = True**, and both matrices had shape **(56, 24)**. This establishes matrix alignment for the selected pair. The comparison assumes identical actual labels, cutoff handling and metric definitions, as designed in `src.evaluation`.

### 7.1 Validation performance

| Model | MAE (MW) | RMSE (MW) | WAPE | MASE |
|---|---:|---:|---:|---:|
| **SARIMA(1,0,0)(0,1,1)[24]** | **1,592.64** | **2,188.18** | **2.26%** | **0.646** |
| SARIMA(1,0,1)(0,1,1)[24] | 1,600.46 | 2,205.38 | 2.27% | 0.649 |
| SARIMA(2,0,0)(0,1,1)[24] | 1,683.63 | 2,291.25 | 2.39% | 0.683 |
| SARIMA(2,0,1)(0,1,1)[24] | 1,807.92 | 2,592.38 | 2.57% | 0.734 |
| Seasonal naive, 24 h | 1,824.31 | 2,508.71 | 2.59% | 0.740 |
| **Prophet C** | **2,397.42** | **3,209.80** | **3.41%** | **0.973** |
| Seasonal naive, 168 h | 2,753.31 | 3,977.69 | 3.91% | 1.117 |

**Key result:** The selected SARIMA reduces MAE by **804.78 MW (33.6%)** and RMSE by approximately **31.8%**, relative to Prophet C. Prophet C improves on the 168-hour seasonal naive but **does not beat the 24-hour seasonal naive** on overall validation MAE.

### 7.2 Bias and peak-demand performance

| Metric | Selected SARIMA | Prophet C |
|---|---:|---:|
| Bias, forecast − actual (MW) | **+64.50** | +564.79 |
| Peak MAE (MW) | **1,716.02** | 2,187.39 |
| Daily peak MAE (MW) | **1,961.61** | 2,799.23 |
| Peak timing hit rate | 96.43% | **98.21%** |

SARIMA is better calibrated on average and more accurate for peak magnitude. Prophet C's reported peak-timing rate is higher by one successful origin out of 56, a small difference that should not be overstated. The exact hit definition should be checked in `evaluation.py` before describing it as exact-hour accuracy.

### 7.3 Interpretation

SARIMA's autoregressive and seasonal error structure can exploit short-term demand persistence that this Prophet specification does not explicitly model. This is consistent with the positive autocorrelation found in Prophet's errors, but is not proof of causality. The two models also have different refitting/updating strategies; their run times are therefore operationally informative but not a strictly controlled speed comparison.

## 8. Conclusions and decisions

1. **Prophet refinement was successful.** Controlled changes reduced validation MAE by about 38% and markedly improved bias and peak magnitude accuracy.
2. **Prophet C is the selected Prophet model.** Lock the **90-day trailing window, daily refitting, seasonality/holiday settings, changepoint prior and publication cutoff**. Locking means freezing the forecasting *strategy*, not one fitted model instance.
3. **SARIMA remains the leading statistical validation model.** `SARIMA(1,0,0)(0,1,1)[24]` achieved lower MAE, RMSE, WAPE, bias and peak-magnitude errors than Prophet C.
4. **Simple benchmarks remain essential.** Prophet C did not beat the 24-hour seasonal naive MAE, demonstrating why model complexity alone is not evidence of superior forecasting.
5. **Do not use held-out test performance to revise these settings.** Complete model selection on validation; then evaluate frozen candidates on the untouched test period according to the project's evaluation protocol.

## 9. Reproducibility and next steps

**Relevant project artifacts**

- `src/models/prophet_model.py`
- `src/models/prophet_diagnostics.py`
- `src/models/prophet_targeted_diagnostics.py`
- `src/models/prophet_refinement.py`
- `config/prophet_selected.yaml` (selected settings, if saved)
- `reports/prophet_validation_scorecard.csv`
- `reports/prophet_validation_predictions.csv`
- `reports/prophet_diagnostics/`
- `reports/prophet_refinement/prophet_refinement_comparison.csv`
- `reports/prophet_refinement/prophet_C_daily_90d_predictions.csv`
- `reports/sarima_validation_scorecard.csv`
- `reports/sarima_(1,0,0)_(0,1,1,24)_validation_predictions.csv`

**Next actions**

1. Commit the selected Prophet configuration and report in Git, recording package versions and the validation origin list.
2. Retain the SARIMA and Prophet prediction matrices and scorecards unchanged.
3. Proceed with XGBoost and LightGBM on the validated origin-anchored feature table, enforcing the training/validation label boundary.
4. Compare all candidates on the same validation protocol, then conduct final held-out testing only after selection is frozen.
5. Document the UTC/local-time and holiday-boundary limitations and consider weather regressors only in a separately designed future experiment.

---

**Evidence and provenance:** Values in this report come from the user's Prophet validation scorecard, refinement comparison CSV, SARIMA validation terminal output, forecast-alignment check, and diagnostic terminal screenshots. Percentages are calculated from those reported values. No unobserved test performance or causal explanation is claimed.
