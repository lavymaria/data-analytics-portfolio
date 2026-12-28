# ERCO Electricity Demand Data Quality Report

**Project:** Electricity Demand Forecasting and Energy Consumption Analytics  
**Pipeline stage:** Week 1, Step 1.3, UTC timestamp and data-quality validation  
**Balancing authority:** ERCO  
**Source:** U.S. Energy Information Administration (EIA), Hourly Electric Grid Monitor  
**Ingestion run ID:** `20261228T171528Z`  
**Report date:** 2026-12-28

## 1. Executive summary

The actual-demand (`D`) and day-ahead forecast (`DF`) series were ingested, audited and checked for hourly UTC continuity. The actual-demand series contains **26,225 observations with no missing hours** within the observed range. The forecast series contains **26,081 observations and 144 absent hourly timestamps**, grouped into five contiguous gaps. Both series span **2024-01-01 00:00 UTC through 2026-12-28 16:00 UTC**.

No null, negative or non-finite values were reported in either series, and the validation script did not detect duplicate UTC timestamps. The source unit is **megawatthours (MWh)**, not MW. Missing DF observations have **not** been interpolated or filled.

**Assessment:** Actual demand is suitable for the next data-preparation stage, subject to confirming the configured study window, source semantics and leakage-safe forecast-origin rules. DF is retained for further investigation, not yet approved as a point-in-time-safe predictor.

## 2. Scope and validation approach

The validation pipeline:

1. Loaded timestamped raw Parquet files from `data/raw/`.
2. Checked required `period` and `value` columns.
3. Parsed timestamps as UTC and checked hourly alignment.
4. Sorted observations and rejected duplicate UTC timestamps.
5. Compared observed timestamps with a complete hourly UTC index between each series' first and last observations.
6. Flagged null, negative and non-finite numeric values without imputing them.
7. Wrote audited Parquet files and missing-hour CSV reports to `data/processed/`.

**Limitation:** Hourly continuity within the observed range does not, by itself, prove completeness against the intended configuration start/end or guarantee the correctness of source timestamps and revisions.

## 3. Data coverage and quality results

| Metric | Actual demand (`D`) | Day-ahead forecast (`DF`) |
|---|---:|---:|
| First UTC timestamp | 2024-01-01 00:00 | 2024-01-01 00:00 |
| Last UTC timestamp | 2026-12-28 16:00 | 2026-12-28 16:00 |
| Observed rows | 26,225 | 26,081 |
| Expected hourly timestamps within range | 26,225 | 26,225 |
| Missing hourly timestamps | 0 | 144 |
| Hourly coverage | 100.00% | 99.45% |
| Null numeric values | 0 | 0 |
| Negative values | 0 | 0 |
| Non-finite values | 0 | 0 |
| Invalid rows (combined flag) | 0 | 0 |
| Duplicate UTC timestamps | 0 (validation passed) | 0 (validation passed) |
| Minimum reported value | 36,190 | 35,130 |
| Maximum reported value | 91,075 | 92,091 |
| Reported units | megawatthours | megawatthours |

Coverage for DF = `26,081 / 26,225 * 100 = 99.45%` (rounded). The two series share the same observed start and end timestamps, so the 144-row difference corresponds to the 144 missing DF hours.

**Units note:** MWh measures energy. For a one-hour interval, MWh divided by one hour gives average MW, but original reported units should remain explicit in analysis and charts.

## 4. Missing day-ahead forecast intervals

The 144 missing DF hours form **five contiguous blocks**:

| Block | First missing timestamp (UTC) | Last missing timestamp (UTC) | Hours |
|---|---|---|---:|
| 1 | 2025-12-05 07:00 | 2025-12-07 06:00 | 48 |
| 2 | 2026-08-06 06:00 | 2026-08-07 05:00 | 24 |
| 3 | 2026-08-09 06:00 | 2026-08-10 05:00 | 24 |
| 4 | 2026-09-04 06:00 | 2026-09-05 05:00 | 24 |
| 5 | 2026-10-05 06:00 | 2026-10-06 05:00 | 24 |
| **Total** | | | **144** |

Monthly distribution: December 2025, 48 hours; August 2026, 48 hours; September 2026, 24 hours; October 2026, 24 hours.

Four blocks begin at **06:00 UTC**. This may reflect a reporting-cycle boundary, but **the cause is unverified**. Potential explanations include source reporting gaps, API retrieval omissions or historical data revisions. Do not assign a cause without checking the ingestion manifest and source records.

## 5. Treatment decisions

- **Preserve raw observations:** Do not overwrite original ingestion files or silently average duplicates.
- **Actual demand:** Retain observed values as the target. Do not invent or replace test actuals.
- **Missing DF:** Keep the 144 absent timestamps documented; do not interpolate or forward-fill them at this stage.
- **Model inputs:** Initial models may use actual-demand history and calendar features, provided each feature is available at its forecast origin.
- **Model comparisons:** Evaluate Seasonal Naive, SARIMA, Prophet, XGBoost and LightGBM on consistent forecast origins and target hours. Define exclusions before evaluation, and report excluded origins.
- **DF as feature or benchmark:** Do not treat the historical DF series as point-in-time safe until forecast issue times, publication availability and possible revisions have been checked.

## 6. Remaining checks before modeling

1. Confirm the intended start/end dates in `config/project.yaml` against the downloaded interval, including the partial final day.
2. Verify that source `period` timestamps are interpreted correctly as UTC and correspond to the intended hourly measurement interval.
3. Check ingestion manifests, pagination/completeness logs and EIA source availability for the five missing DF blocks.
4. Investigate forecast issue timestamps, historical revisions and availability at each forecast origin before using DF as an input or operational benchmark.
5. Establish the local-time forecast-origin rule, forecast horizon and target-hour alignment; explicitly account for daylight saving time.
6. Specify chronological training/validation/test windows and leakage-safe lag/rolling feature calculations.
7. Consider additional domain checks for zero values, outliers and implausible hourly changes; these were not covered by the reported basic validation metrics.

## 7. Reproducibility and generated artifacts

**Raw inputs**

- `data/raw/ERCO_D_20261228T171528Z.parquet`
- `data/raw/ERCO_DF_20261228T171528Z.parquet`
- Corresponding ingestion manifest JSON files and quality summary JSON from the same run.

**Scripts**

- `src/validate.py`
- `src/inspecting_missing_hrs.py`

**Audited outputs**

- `data/processed/ERCO_D_audited.parquet`
- `data/processed/ERCO_DF_audited.parquet`
- `data/processed/ERCO_D_missing_hours.csv`
- `data/processed/ERCO_DF_missing_hours.csv`
- `data/processed/ERCO_DF_missing_blocks.csv`

**Evidence basis:** Results transcribed from the user's validation, date-coverage and missing-block console outputs on 2026-12-28. No independent re-query of the EIA API was performed for this report.

## 8. Conclusion

**Step 1.3 is complete as a basic data-quality audit.** The actual-demand series has continuous hourly UTC coverage within the observed range and no flagged invalid values. The DF series has five documented missing blocks totaling 144 hours, equivalent to 0.55% of expected hourly timestamps. These gaps do not require altering the actual-demand target. Proceed to canonical time-index preparation and forecast-origin alignment, while keeping DF availability and revisions as open investigation items.
