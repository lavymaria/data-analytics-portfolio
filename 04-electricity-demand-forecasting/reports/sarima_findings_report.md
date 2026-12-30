# ERCOT Electricity Demand Forecasting: SARIMA Findings

**Stage:** Validation, residual diagnostics and frozen model selection  
**Status:** SARIMA specification selected on validation; **held-out test completed** (see Section 9).  
**Data:** Audited ERCOT hourly demand (`D`), UTC hour-ending timestamps; forecast origins at local midnight; next 24 elapsed hours forecast.  
**Evaluation:** 56 common validation origins, publication-lag-aware historical availability, 90-day (2,160-hour) rolling fitting windows, refit every seven origins, training-only MASE scale and peak threshold.

## 1. Stationarity and seasonal structure

The original demand series showed strong daily oscillation and ACF peaks near multiples of 24 hours. First differencing reduced some level effects but retained strong daily periodicity; 24-hour seasonal differencing substantially reduced the dominant daily pattern.

| Series | ADF p | KPSS reported p | Interpretation |
|---|---:|---:|---|
| Level | 0.028401 | 0.01 | ADF and KPSS give conflicting stationarity evidence. |
| First difference | 6.14e-14 | 0.10 | Consistent with stationarity under both tests. |
| Seasonal difference (24) | 2.43e-11 | 0.10 | Consistent with stationarity under both tests; better suppresses visible daily periodicity. |

KPSS warnings mean 0.01 and 0.10 are lookup-table bounds, not exact p-values. These findings motivated candidate models with `D=1`, `s=24`, and initially `d=0`.

## 2. Initial SARIMA validation

| Model | MAE (MW) | RMSE (MW) | MASE | Peak MAE (MW) | Runtime (s) |
|---|---:|---:|---:|---:|---:|
| **SARIMA(1,0,0)(0,1,1,24)** | **1592.644** | **2188.178** | **0.646** | 1716.016 | 50.309 |
| SARIMA(1,0,1)(1,1,1,24) | 1616.168 | 2266.412 | 0.656 | **1616.714** | 145.101 |
| SARIMA(1,0,1)(1,1,0,24) | 1659.044 | 2257.263 | 0.673 | 1804.278 | 126.572 |
| Seasonal naive 24 | 1824.315 | 2508.713 | 0.740 | 1655.493 | ~0 |
| Seasonal naive 168 | 2753.314 | 3977.694 | 1.117 | 2477.878 | ~0 |

The winning SARIMA reduced validation MAE by approximately **12.7%** versus Seasonal Naive 24. The more complex `(1,0,1)(1,1,1,24)` had better peak MAE but worse overall MAE and greater runtime. All SARIMA candidates reported convergence.

## 3. Forecast-error analysis

For forecast error defined as **actual minus forecast**, the leading models yielded:

| Metric | Overall winner | Peak-focused alternative |
|---|---:|---:|
| Overall MAE (MW) | 1592.644 | 1616.168 |
| Overall bias (MW) | -64.499 | -183.783 |
| Peak MAE (MW) | 1716.016 | 1616.714 |
| Peak bias (MW) | -24.853 | -14.666 |
| Peak observations | 598 | 598 |

Negative bias means average overprediction. Error-by-horizon plots show relatively low errors at horizons 1–5, an increase around 6–8, and the largest errors around 14–19 before declining toward 24. Bias changes sign around horizons 10–11, suggesting the forecast daily profile differs from the observed profile. Because origins occur at local midnight, horizon and local time-of-day are confounded; the plots alone cannot distinguish these effects or prove a weather cause.

## 4. Fitted-model residual diagnostics

The selected SARIMA was fitted on 2,160 training observations spanning approximately **13 May to 11 August 2026 UTC**. It converged (AIC **32925.046**); after a 49-observation initialization burn-in, **2,111** residuals remained.

| Diagnostic | Result |
|---|---:|
| Mean residual | +1.633 MW |
| Residual standard deviation | 589.123 MW |
| One-step fitted residual MAE | 450.854 MW |
| One-step fitted residual RMSE | 588.986 MW |
| Maximum absolute residual | 2178.376 MW |
| Mean standardized residual | 0.003 |
| Standardized residual standard deviation | 1.012 |

The one-step in-sample residual MAE is **not directly comparable** to multi-horizon validation MAE.

**Ljung–Box tests on standardized residuals:**

| Lag | Statistic | Displayed p-value |
|---|---:|---:|
| 24 | 1780.53501 | 0.0 |
| 48 | 2058.28520 | 0.0 |
| 168 | 2953.49444 | 0.0 |

The displayed zeros represent extremely small p-values. The no-autocorrelation null is rejected at all tested lags. Residual ACF shows strong positive short-lag correlation (lag 1 approximately 0.7) and additional seasonal features. The residual time plot is centered near zero but has intermittent large errors and possible variance clustering. **The model residuals are not white noise.** This is a model limitation, not proof that its out-of-sample forecasts are unusable.

## 5. Targeted refinement experiment

Three additional models tested whether short-term AR/MA terms could improve validation performance. All reported convergence.

| Model | MAE (MW) | RMSE (MW) | MASE | Peak MAE (MW) | Runtime (s) |
|---|---:|---:|---:|---:|---:|
| **SARIMA(1,0,0)(0,1,1,24)** | **1592.644** | **2188.178** | **0.646** | 1716.016 | 87.784 |
| SARIMA(1,0,1)(0,1,1,24) | 1600.461 | 2205.381 | 0.649 | 1638.429 | 357.582 |
| SARIMA(2,0,0)(0,1,1,24) | 1683.635 | 2291.246 | 0.683 | **1606.314** | 55.993 |
| SARIMA(2,0,1)(0,1,1,24) | 1807.921 | 2592.380 | 0.734 | 1687.974 | 97.553 |

None improved overall MAE. `(2,0,0)(0,1,1,24)` gave the best peak MAE in this refinement but worse general accuracy. Runtime varied across runs, so it should not be treated as a controlled performance benchmark.

## 6. Frozen decision and limitations

**Freeze SARIMA(1,0,0)(0,1,1,24)** as the overall-accuracy benchmark, using the same 90-day window, seven-origin refit interval, no deterministic trend, and publication-lag assumptions. The choice is based on validation MAE, supported by RMSE, MASE, convergence and relative simplicity.

Limitations to document:
- Residual autocorrelation remains significant; the model does not fully explain demand dynamics.
- Strong time-of-day differences in errors remain, especially around horizons 14–19.
- Peak MAE is not best among candidates; selection prioritizes overall MAE.
- No weather or explicit weekly calendar regressors are included.
- A fixed publication lag is an operational assumption, not verification of each EIA record's historical publication timestamp.
- A 90-day fitting window may not capture annual demand changes.

## 7. Held-out test protocol (executed; see Section 9)

Use `src/models/sarima_test.py` **once for final assessment**:

1. Keep the frozen model specification and fitting/refit rules unchanged.
2. Evaluate at the predefined test origins, with only publication-available history at each origin. Rolling refits may use observations that become available during the test period, but must not use future information.
3. Restrict all three models (frozen SARIMA, Seasonal Naive 24 and Seasonal Naive 168) to the same complete target origins.
4. Keep the MASE denominator and peak threshold fixed from the original training period.
5. Report MAE, RMSE, MASE, WAPE, bias, peak MAE, daily-peak MAE, peak-timing hit rate, convergence and runtime.
6. Do **not** tune SARIMA based on test outcomes. Carry the same test protocol to Prophet, XGBoost and LightGBM for a fair final comparison.

**Expected output files:** `reports/sarima_frozen_test_predictions.csv` and `reports/sarima_test_scorecard.csv`. Final test scores and interpretation are reported in Section 9.

## 8. Project evidence

- `reports/stationarity_tests.csv`
- `reports/stationarity.png`
- `reports/sarima_initial_validation_scorecard.csv` (if preserved)
- `reports/sarima_refinement_scorecard.csv` (if preserved)
- `reports/sarima_residual_diagnostics.png`
- `reports/sarima_residual_summary.csv`
- `reports/sarima_ljung_box.csv`
- `src/evaluation.py`, `src/models/sarima.py`, `src/models/sarima_residuals.py`

All figures in this report are taken from the user's shared validation and diagnostic outputs. No test-set results have been assumed.

---

## 9. Final held-out test evaluation (completed)

**Status update:** The held-out test has now been run using the frozen `SARIMA(1,0,0)(0,1,1,24)` specification. The earlier statement in the report header and Section 7 that testing was pending is superseded by this section.

The test covered **56 of 56 predefined origins** (1,344 hourly forecast targets), with identical origins for SARIMA and both seasonal-naive benchmarks. The SARIMA implementation reported **8 of 8 successful refit convergences**. Test results were not used to change the selected SARIMA specification.

### 9.1 Test scorecard

| Metric | Frozen SARIMA | Seasonal Naive 24 | Seasonal Naive 168 |
|---|---:|---:|---:|
| MAE (MW) | **1,814.806** | 2,139.533 | 4,684.947 |
| RMSE (MW) | **2,734.222** | 3,216.161 | 6,503.345 |
| MASE | **0.73646** | 0.86823 | 1.90118 |
| WAPE | **0.03427** | 0.04040 | 0.08846 |
| Forecast bias, predicted minus actual (MW) | **+33.180** | +92.392 | +1,109.282 |
| Peak MAE (MW) | **2,265.575** | 2,793.545 | 7,534.886 |
| Daily peak MAE (MW) | **2,346.807** | 2,490.357 | 6,067.464 |
| Peak timing hit rate (within 1 hour) | 73.21% | **76.79%** | 66.07% |
| Test peak-demand hours | 44 | 44 | 44 |
| Total recorded runtime (s) | 99.397 | ~0 | ~0 |

**Sign convention:** The shared `metrics()` function computes `bias = predicted - actual`, unlike the separate forecast-error analysis, which used `actual - predicted`. Positive test bias here therefore means average **overprediction**.

### 9.2 Comparison and interpretation

- **MAE improvement versus Seasonal Naive 24:** `(2139.533 - 1814.806) / 2139.533 = 15.18%` lower error.
- **RMSE improvement versus Seasonal Naive 24:** approximately **14.98%** lower error.
- **Peak MAE improvement versus Seasonal Naive 24:** approximately **18.90%** lower error, although the test includes only **44 peak-demand observations** under the training-defined threshold.
- **Daily peak magnitude:** SARIMA's daily peak MAE was lower than Seasonal Naive 24's.
- **Daily peak timing:** Seasonal Naive 24 had a higher within-one-hour hit rate (76.79% versus 73.21%). SARIMA is **not** best on every operational metric.
- **Validation-to-test change:** SARIMA MAE rose from **1,592.644 MW** on validation to **1,814.806 MW** on test. This is a change across different periods, not evidence by itself of overfitting.

### 9.3 Final conclusion

The independent test supports retaining **SARIMA(1,0,0)(0,1,1,24)** as the frozen SARIMA benchmark: it improves overall error, large-error performance and peak-demand magnitude accuracy relative to both seasonal-naive baselines on the common test origins. Its weaker peak-timing hit rate and previously observed significant residual autocorrelation remain documented limitations.

The frozen specification should **not be retuned using these test results**. For a fair cross-family comparison, Prophet, XGBoost and LightGBM should follow the same forecast-origin, publication-availability and target-time conventions, with model choices made on validation rather than the test set.

**Evidence:** `reports/sarima_test_scorecard.csv` and `reports/sarima_frozen_test_predictions.csv`.
