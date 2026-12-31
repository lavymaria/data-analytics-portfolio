# Feature Engineering Report

**Project:** Electricity Demand Forecasting and Energy Consumption Analytics  
**System:** ERCOT (EIA respondent ERCO)  
**Stage:** Step 3.1, Shared Calendar and Origin-Anchored Features  
**Status:** Feature generation and implemented validation checks passed  
**Report date:** 31 December 2026

## 1. Executive summary

A supervised-learning feature dataset was built for 24-hour-ahead electricity-demand forecasting. Each daily forecast origin contributes 24 rows, one per horizon. The pipeline combines known-in-advance calendar variables with lagged demand and rolling statistics calculated from historical observations available at the forecast origin. Two lag-availability flags distinguish observed target-relative lags from fallback values.

The exported training dataset contains **22,704 rows, 22 columns and 946 origins**; validation contains **1,344 rows, 22 columns and 56 origins**. Both passed the implemented structural checks, and two feature unit tests passed. These results support progression to model development, subject to the remaining leakage and label-integrity checks documented below.

## 2. Forecasting design

- **Forecast unit:** one origin–horizon pair.
- **Horizons:** 1–24 hours after each forecast origin.
- **Rows per origin:** 24.
- **Target:** hourly demand (`target_value`) at `target_utc`.
- **Availability cutoff:** `origin_utc - settings.PUBLICATION_LAG_HOURS`.
- **Calendar convention:** target timestamps converted to `settings.LOCAL_TIMEZONE` for calendar features (intended ERCOT local time: `America/Chicago`).
- **Source code:** `src/features/build_features.py`; validation code: `src/features/validate_features.py`; unit tests: `tests/test_features.py`.
- **Data exports:** `data/processed/features_train.parquet` and `data/processed/features_validation.parquet`.

This structure matches the project's origin-based 24-hour evaluation protocol, allowing later machine-learning forecasts to be compared on the same origin/horizon grid as statistical benchmarks.

## 3. Feature definitions

| Category | Columns | Description |
|---|---|---|
| Identifiers | `origin_utc`, `target_utc`, `horizon` | Forecast issue time, prediction time and lead time; not ordinary numeric predictors. |
| Calendar | `hour`, `weekday`, `month`, `dayofyear`, `weekend`, `holiday_us` | Known-ahead target-time attributes; `holiday_us` uses US federal holidays. |
| Origin-anchored demand | `origin_lag_0` through `origin_lag_3` | Latest four published demand observations at the origin. |
| Target-relative demand | `target_lag_24`, `target_lag_168` | Demand 24 or 168 hours before the target, used only if the source timestamp is at/before the cutoff. |
| Rolling statistics | `roll_mean_24`, `roll_max_24`, `roll_mean_168`, `roll_max_168` | Mean and maximum over the most recent 24 and 168 available observations. |
| Availability indicators | `target_lag_24_available`, `target_lag_168_available` | Binary flags identifying whether each target-relative lag was actually available. |
| Label | `target_value` | Observed demand at the forecast target, used for supervised training/evaluation only. |

The table has **22 columns total**: 3 identifiers, 6 calendar variables, 4 origin lags, 2 target-relative lags, 4 rolling statistics, 2 availability flags and 1 label. The two timestamp identifiers and target label must be excluded from the numeric predictor matrix; the horizon may be used as a predictor.

### Leakage-control design

1. Restrict demand history to timestamps at or before the publication cutoff.
2. Compute origin-anchored lags and rolling statistics only from that restricted history.
3. For target-relative lags, check `target_utc - lag <= cutoff` before retrieving demand.
4. Where a target-relative lag is unavailable, substitute `origin_lag_0` and retain its availability flag.
5. Generate target labels separately from predictors.

**Important:** Passing structural checks does not by itself prove the actual historical-data cutoff was enforced correctly. That requires inspecting the implementation and source timestamp conventions.

## 4. Dataset construction results

| Measure | Training | Validation |
|---|---:|---:|
| Rows | 22,704 | 1,344 |
| Columns | 22 | 22 |
| Forecast origins | 946 | 56 |
| Horizons per origin | 24 | 24 |
| Missing values | 0 | 0 |
| Incomplete origins | 0 | 0 |
| Duplicate origin–horizon pairs | 0 | 0 |
| Inconsistent origin-anchored features | 0 | 0 |
| Target timestamp mismatches | 0 | 0 |
| Missing target labels | 0 | 0 |

**Combined:** 24,048 origin–horizon observations from 1,002 origins. These observations are not independent because rows within an origin share historical features.

### Initial history exclusion

The generation log skipped the first seven daily origins, **1–7 January 2024 at 06:00 UTC**, due to insufficient 168-hour history. The first displayed retained origin was **8 January 2024 at 06:00 UTC**. This is consistent with the minimum-history requirement.

## 5. Descriptive demand findings

The following figures are from the exported labels, assuming the processed EIA demand unit is MW.

| Statistic | Training | Validation |
|---|---:|---:|
| Count | 22,704 | 1,344 |
| Mean | 55,070.66 | 70,393.91 |
| Standard deviation | 10,673.59 | 10,965.10 |
| Minimum | 36,190 | 48,293 |
| 25th percentile | 47,081.75 | 61,024.75 |
| Median | 52,580 | 68,822 |
| 75th percentile | 61,438.25 | 80,468.25 |
| Maximum | 91,075 | 90,741 |

Mean validation demand was approximately **27.8% higher** than mean training demand: `(70,393.91 / 55,070.66 - 1) × 100`. This is a meaningful distribution shift for model assessment, but the summary alone does not identify its cause. Forecast errors should be examined by horizon, season and demand level.

### Target-relative lag availability

- `target_lag_24_available`: training mean **0.916667**, meaning about **91.67%** of rows used an available 24-hour lag and **8.33%** used the fallback.
- `target_lag_168_available`: training mean **1.0**, meaning the weekly lag was available for all training rows in the displayed summary.

These availability rates reflect the cutoff and horizon design and should be retained for model interpretation.

## 6. Validation and testing evidence

### Dataset validation

The command `python -m src.features.validate_features` completed with:

- `SUCCESS: TRAIN DATASET PASSED ALL CHECKS.`
- `SUCCESS: VALIDATION DATASET PASSED ALL CHECKS.`
- `ALL FEATURE VALIDATION CHECKS PASSED`

Checks covered missing values, 24 horizons per origin, duplicate pairs, consistency of origin-anchored features, `target_utc = origin_utc + horizon hours`, and missing labels.

### Unit tests

The command `python -m pytest tests/test_features.py -v` reported **2 passed, 1 warning in 1.94s**:

1. `test_future_changes_do_not_change_features` — **PASSED**. In the tested scenario, altering future demand did not alter origin features.
2. `test_24_horizons_have_unique_targets` — **PASSED**. All 24 target timestamps for an origin were distinct.

The warning was an AnyIO pytest-plugin deprecation warning concerning `CallSpec2` and pytest 10. It did not fail the tests.

## 7. Remaining controls before fitting models

The following checks are **not yet independently confirmed** by the supplied outputs:

1. **Publication-cutoff audit:** Confirm `history()` and the feature builder use only demand at or before `origin - PUBLICATION_LAG_HOURS`, with correct hourly timestamp semantics.
2. **Label integrity:** Compare each exported `target_value` directly against `load_series('D')` at its `target_utc`; timestamp alignment alone does not prove label-value alignment.
3. **Training/validation boundary:** Before fitting, filter supervised training examples to `target_utc < splits['validation'][0]`. The raw training export may contain late-origin labels that cross this boundary.
4. **Fit-time availability:** Ensure labels used to fit any model would have been published by its simulated training/retraining time.
5. **Calendar semantics:** Verify `LOCAL_TIMEZONE` and document that US federal holidays are an approximation to ERCOT-specific holiday effects.
6. **Validation reproducibility:** Preserve the exact origin lists, feature column list, configuration and package versions with model outputs.

The following training-time filter is required:

```python
validation_start = splits['validation'][0]
train_df = train_df.loc[train_df['target_utc'] < validation_start].copy()
```

## 8. Conclusions and next steps

**Conclusion:** Feature generation succeeded, both exported datasets passed the implemented structural validation checks, and both feature unit tests passed. The data is ready for the final temporal-integrity audit, after which it can be used for supervised models such as XGBoost and LightGBM.

**Next steps:**

1. Audit cutoff enforcement and label alignment against `src/evaluation.py` and `config/settings.py`.
2. Apply the training-label boundary filter before supervised fitting.
3. Preserve a consistent 24-hour origin-based evaluation grid for all models.
4. Run the next planned **Prophet weekly-refit validation** separately. Prophet uses its own time-series fitting inputs rather than this supervised feature table.
5. Compare future model scorecards against the established seasonal naive and SARIMA benchmarks, including performance during high-demand hours.

---

*Evidence basis: terminal outputs and screenshots supplied during Step 3.1 feature generation, validation and unit testing. No unreported model performance metrics are inferred.*
