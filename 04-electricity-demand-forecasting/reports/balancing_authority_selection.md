# Balancing Authority Selection

**Project:** Electricity Demand Forecasting and Energy Consumption Analytics Using Machine Learning  
**Selected authority:** Electric Reliability Council of Texas (ERCOT)  
**EIA respondent ID:** `ERCO`  
**Decision:** Select ERCO for the initial forecasting pipeline  
**Evaluation window:** 2024-01-01 00:00 UTC through 2026-11-30 23:00 UTC  
**Data source:** U.S. Energy Information Administration (EIA), hourly RTO region data (`electricity/rto/region-data`)  
**Series:** `D` (actual demand), `DF` (day-ahead demand forecast)

## Purpose

Compare PJM and ERCO using observed hourly data quality before committing to a single balancing authority for forecasting. Prioritize a complete, usable actual-demand target series, while checking the availability of paired day-ahead forecasts as an operational benchmark.

## Selection criteria

- Actual-demand timestamp and numeric-value completeness
- Duplicate timestamps and negative or zero demand values
- Day-ahead forecast availability and valid actual–forecast timestamp pairs
- Consistency across multiple years

## Observed results

The figures below are from the project's EIA API comparison runs, as shared in the terminal output. The 2026 period covers January through November only.

| Period | Authority | Expected hours | Actual demand timestamps | Missing actual values | Forecast timestamps | Missing forecast hours | Valid actual–forecast pairs |
|---|---|---:|---:|---:|---:|---:|---:|
| 2024 | PJM | 8,784 | 8,784 | 22 | 8,736 | 48 | 8,736 |
| 2024 | ERCO | 8,784 | 8,784 | 0 | 8,784 | 0 | 8,784 |
| 2025 | PJM | 8,760 | 8,760 | 0 | 8,735 | 25 | 8,735 |
| 2025 | ERCO | 8,760 | 8,760 | 0 | 8,712 | 48 | 8,712 |
| Jan–Nov 2026 | PJM | 8,016 | 8,016 | 0 | 7,968 | 48 | 7,968 |
| Jan–Nov 2026 | ERCO | 8,016 | 8,016 | 0 | 7,920 | 96 | 7,920 |
| **Total** | **PJM** | **25,560** | **25,560** | **22** | **25,439** | **121** | **25,439** |
| **Total** | **ERCO** | **25,560** | **25,560** | **0** | **25,416** | **144** | **25,416** |

Across the inspected periods, both authorities had zero reported duplicate timestamps, negative demand values, and zero demand values. The reported paired counts come from matching timestamps after dropping nonnumeric values. The 2024 PJM pairing count should be rechecked against the 22 missing actual values to confirm that none overlap forecasted hours.

### Aggregate comparison

| Metric | PJM | ERCO |
|---|---:|---:|
| Valid actual-demand observations | 25,538 / 25,560 (99.91%) | 25,560 / 25,560 (100.00%) |
| Forecast timestamp coverage | 25,439 / 25,560 (99.53%) | 25,416 / 25,560 (99.44%) |
| Reported valid paired hours | 25,439 | 25,416 |

## Decision and rationale

**ERCO is selected** because its actual-demand target series had no missing numeric values across the inspected periods, compared with 22 for PJM. PJM had a slight advantage in forecast coverage (23 more hours across the entire window), but ERCO's uninterrupted target series is preferable for the project's initial hourly forecasting pipeline. Both candidates are otherwise strong, and the observed difference in forecast coverage is small.

The decision is based on *data quality*, not on an assertion that ERCOT is inherently easier to forecast or that it will produce lower model errors.

## Project configuration

Use one authoritative configuration file, `config/settings.py`, with at least:

- `BALANCING_AUTHORITY = "ERCO"`
- `LOCAL_TIMEZONE = "America/Chicago"`
- `TIMEZONE = "UTC"` for the canonical hourly index
- `START_DATE = "2024-01-01T00:00:00Z"`
- `FORECAST_HORIZON = 24`
- `VALIDATION_DAYS = 56`
- `TEST_DAYS = 56`
- `API_PAGE_SIZE = 5000`
- Actual demand type `D`; day-ahead forecast type `DF`


## Remaining validation before modeling

1. Check the API-reported units for `D` and `DF` and label power versus hourly energy correctly.
2. Validate against a full UTC hourly index, including any missing numeric values, and investigate outliers or abrupt changes.
3. Confirm valid actual–forecast pairs by timestamp and numeric value, including the 2024 PJM overlap caveat.
4. Check local-time conversions and daylight-saving transitions when constructing calendar features and forecast origins.
5. Preserve raw responses and record retrieval dates; EIA historical data may be revised.
6. Use chronological train/validation/test splits and prevent future information leakage.

## Reproducibility

Comparison script: `src/compare_balancing_authorities.py`  
Expected output reports: `reports/ba_comparison_2024.csv`, `reports/ba_comparison_2025.csv`, `reports/ba_comparison_2026.csv`

**Source:** EIA Open Data API, https://api.eia.gov/v2/electricity/rto/region-data/ . Figures above are transcribed from the project's user-provided terminal outputs, not independently re-downloaded for this report.
