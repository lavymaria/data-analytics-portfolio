# ERCOT Electricity Demand Forecasting
## Week 1: Exploratory Data Analysis Report

**Report date:** 29 December 2026  
**Project:** Electricity Demand Forecasting and Energy Consumption Analytics  
**Balancing authority:** Electric Reliability Council of Texas (ERCOT/ERCO)  
**Data source:** U.S. Energy Information Administration (EIA-930)  
**Data frequency:** Hourly  
**Local timezone:** America/Chicago  
**Data ingestion:** 28 December 2026  
**Analysis scope:** Training data only



## 1. Executive Summary

This report presents the exploratory analysis of hourly electricity demand in the ERCOT balancing authority from January 2024 through August 2026.

The objective is to understand demand patterns, assess data quality, identify forecasting challenges, and establish a reliable foundation for advanced time series modelling.

### Key findings

1. **Complete training data:** All 22,871 expected hourly observations are available, giving 100% completeness.
2. **Strong daily seasonality:** Electricity demand exhibits a pronounced 24-hour cycle.
3. **Seasonal variation:** Summer demand is generally higher, with pronounced afternoon and evening peaks.
4. **Weekday-weekend differences:** Demand patterns differ, particularly during morning hours.
5. **Extreme demand:** Maximum observed hourly demand reached 91,075 MWh in July 2026.
6. **Forecasting baselines:** The 24-hour seasonal naive model outperformed the 168-hour seasonal naive model on validation data.
7. **Data leakage prevention:** Exploratory analysis and baseline evaluation use fixed chronological splits.
8. **Benchmark limitation:** Historical EIA day-ahead forecasts lack verified publication timestamps and are therefore treated as retrospective reference forecasts.

The findings support further investigation of seasonal statistical models and machine learning approaches.


## 2. Dataset Description

### 2.1 Data source

The dataset was obtained from the EIA Hourly Electric Grid Monitor.

It contains hourly electricity demand observations reported by ERCOT.

The primary series used for analysis is:

- **Respondent:** ERCO
- **Data type:** D (Actual Demand)
- **Frequency:** Hourly
- **Units:** Megawatthours (MWh)
- **Timestamp standard:** UTC
- **Local timezone:** America/Chicago

EIA timestamps identify the ending hour of each observation. Calendar features are therefore derived using the beginning of the corresponding hourly interval.

### 2.2 Chronological data splits

The project uses fixed chronological splits to prevent future information from influencing model development.

| Dataset | Period | Daily forecast origins |
|---|---|---:|
| Training | 1 Jan 2024 – 10 Aug 2026 | 953 |
| Validation | 11 Aug 2026 – 5 Oct 2026 | 56 |
| Testing | 6 Oct 2026 – 30 Nov 2026 | 56 |

**Forecasting configuration:**

- Forecast origin: Local midnight
- Forecast horizon: Next 24 elapsed hours
- Evaluation frequency: Daily
- Model selection: Validation period
- Final evaluation: Reserved test period

The exploratory analysis uses training observations only.

The test period remains untouched during model development.



## 3. Data Quality Assessment

### 3.1 Training-data completeness

The training dataset was checked for missing hourly observations.

| Quality indicator | Result |
|---|---:|
| Expected hourly observations | 22,871 |
| Available hourly observations | 22,871 |
| Missing observations | 0 |
| Completeness | **100.0%** |

The training series extends from:

**2024-01-01 06:00 UTC to 2026-08-11 04:00 UTC.**

The final observation precedes the first validation origin.

### Interpretation

The training dataset contains a continuous sequence of hourly demand observations.

This is important because:

- SARIMA requires consistent temporal spacing.
- Prophet uses historical timestamps to estimate trends and seasonality.
- XGBoost and LightGBM require correctly aligned lagged and rolling features.
- Missing observations can distort autocorrelation and model evaluation.

No interpolation is required to address missing training hours.

### 3.2 Extreme observations

Unusually large hourly changes and extreme demand values were inspected.

The largest changes reached approximately 5,800 MWh between consecutive hours.

Two periods received additional attention:

| Period | Observation |
|---|---|
| 22 July 2026 | Demand increased sharply, broadly consistent with the archived EIA forecast profile. |
| 9 June 2025 | Actual demand fell more abruptly than the archived forecast before returning closer to it. |

These comparisons do not establish the causes of the changes.

The available evidence does not justify automatically removing these observations.



## 4. Descriptive Statistics

### 4.1 Training demand statistics

| Statistic | Demand (MWh) |
|---|---:|
| Count | 22,871 |
| Mean | 55,017 |
| Standard deviation | 10,655 |
| Minimum | 36,190 |
| 1st percentile | 38,440 |
| 10th percentile | 43,284 |
| Median | 52,496 |
| 90th percentile | 71,557 |
| 99th percentile | 82,244 |
| Maximum | 91,075 |

*Values are rounded to the nearest MWh.*

### 4.2 Demand variability

The coefficient of variation measures the standard deviation relative to the mean.

\[
CV=\frac{\sigma}{\mu}\times100
\]

Using the training statistics:

\[
CV=\frac{10,655}{55,017}\times100
\]

\[
\boxed{CV\approx19.4\%}
\]

### Interpretation

Hourly electricity demand exhibits substantial variability.

A constant-average forecasting model would therefore fail to capture important fluctuations.

Models should account for:

- Time of day
- Day of week
- Seasonal changes
- Demand persistence
- Potential weather effects
- Exceptional demand conditions

### 4.3 Demand distribution

The mean exceeds the median:

- Mean: 55,017 MWh
- Median: 52,496 MWh

This is consistent with a distribution containing relatively high-demand observations that pull the mean upward.

The upper tail is particularly important for electricity forecasting because peak demand can create operational challenges.

The 90th percentile, **71,557 MWh**, is used as the training-derived peak-demand threshold in the evaluation framework.



## 5. Temporal Demand Patterns

### 5.1 Daily seasonality

The autocorrelation analysis indicates a strong daily cycle.

In the final eight weeks of training:

- Autocorrelation at lag 24 was approximately 0.94.
- Autocorrelation at lag 168 was approximately 0.75.

These values indicate substantial dependence between demand observations separated by one day and one week.

However, strong autocorrelation does not independently establish stationarity or stable seasonal relationships.

Trend, persistence, and changing demand levels may contribute to these correlations.

### Modelling implication

The analysis supports investigating:

- Seasonal differencing at lag 24.
- Daily seasonal components in SARIMA.
- Lag-24 features for machine learning models.
- Weekly seasonal effects where supported by validation performance.

Further stationarity and differencing analysis will be conducted during model development.

### 5.2 Seasonal demand patterns

Demand profiles vary across months.

The exploratory plots indicate:

- Pronounced summer afternoon and evening peaks.
- Some winter periods with morning and evening demand peaks.
- Lower-demand periods during parts of spring.
- Changing daily demand shapes across seasons.

Summer demand is particularly important in ERCOT.

The highest training observations occurred during July 2026.

Weather is a plausible driver, but its contribution has not yet been quantified.

### 5.3 Weekday versus weekend demand

The hourly profiles indicate differences between weekday and weekend demand.

The largest observed difference occurs during morning hours, particularly around 06:00–08:00 local time.

Weekend demand is approximately 4,000 MWh lower during parts of this period.

This may reflect differences in commercial, industrial, and household activity.

However, demand differences can also be influenced by weather and seasonal conditions.

### Modelling implication

Candidate features include:

- Hour of day
- Day of week
- Weekend indicator
- Month
- Day of year
- Interactions between hour and day type

These features may help machine learning models capture changing demand profiles.


## 6. Extreme Demand Analysis

### 6.1 Highest observed demand

The maximum training observation was:

**91,075 MWh**

Recorded at:

**22 July 2026, 23:00 UTC**

This corresponds to the hour ending at approximately 18:00 Central Daylight Time.

The ten highest training observations were concentrated in late July 2026.

This indicates the importance of accurately forecasting extreme summer demand.

### 6.2 Lowest observed demand

The minimum training observation was:

**36,190 MWh**

Recorded at:

**24 March 2024, 10:00 UTC**

This corresponds to the hour ending at approximately 05:00 Central Daylight Time.

The lowest observations were concentrated in early-morning periods during February, March, and April 2024.

### 6.3 Forecasting implications

Models should be evaluated on both average forecasting accuracy and their ability to predict extreme demand.

A model may achieve low overall MAE while performing poorly during peak-demand periods.

Therefore, peak-specific evaluation metrics are necessary.



## 7. Baseline Forecast Evaluation

Two seasonal naive forecasting models were evaluated using the validation period.

An archived EIA day-ahead forecast was included as a retrospective reference benchmark.

### 7.1 Validation coverage

| Indicator | Result |
|---|---:|
| Total validation origins | 56 |
| Common evaluated origins | 54 |
| Excluded origins | 2 |
| Missing actual-demand origins | 0 |
| Incomplete EIA forecast origins | 2 |

The incomplete EIA forecast origins occurred on:

- 4 September 2026
- 5 October 2026

Both dates are expressed in America/Chicago local time.

The evaluation used the same 54 origins for all three forecasting methods.

### 7.2 Validation performance

| Metric | Seasonal Naive 24 | Seasonal Naive 168 | EIA Day-Ahead* |
|---|---:|---:|---:|
| Evaluated origins | 54 | 54 | 54 |
| MAE (MWh) | 1,789.29 | 2,637.18 | **967.41** |
| RMSE (MWh) | 2,442.77 | 3,785.76 | **1,265.47** |
| WAPE | 2.53% | 3.73% | **1.37%** |
| MASE | 0.726 | 1.070 | **0.393** |
| Bias (MWh) | +318.68 | +1,196.46 | -167.27 |
| Peak MAE (MWh) | 1,653.60 | 2,466.72 | **1,034.19** |
| Daily peak MAE (MWh) | 1,448.48 | 3,379.82 | **1,258.26** |
| Peak timing hit rate | 92.6% | **96.3%** | **96.3%** |

*The EIA forecast is a retrospective benchmark. Its historical availability at the midnight forecasting origin has not been established.*

### 7.3 Interpretation

**Daily seasonal naive forecasting**

The 24-hour seasonal naive model outperformed the 168-hour baseline on overall forecasting error.

Its MAE was approximately 32% lower.

This suggests that recent daily demand patterns are particularly informative during the validation period.

**Weekly seasonal naive forecasting**

The weekly baseline produced higher overall errors.

However, it achieved a slightly higher peak-timing hit rate.

This suggests that weekly patterns may still contain useful information even when they are less effective as a standalone forecasting method.

**EIA retrospective benchmark**

The archived EIA forecasts achieved the lowest MAE and RMSE.

However, their historical publication timestamps were not available in the extracted dataset.

Consequently, these results cannot yet be interpreted as performance achievable at the project's midnight forecasting origin.



## 8. EIA Forecast Availability Assessment

The archived forecast dataset contains:

- Forecast target timestamp
- Forecast demand value
- Balancing authority
- Forecast type
- Data extraction timestamp
- Data validation indicator

The recorded extraction timestamp was:

**2026-12-28 17:15:28 UTC**

This identifies when the historical data was retrieved, not when each forecast was originally issued or published.

The dataset does not contain a verified historical publication timestamp for each forecast.

### Decision

The EIA day-ahead forecast will remain a **retrospective reference benchmark**.

It will not be used as a predictor in operational midnight forecasting models without additional evidence of historical availability.

This distinction is necessary to avoid look-ahead bias.



## 9. Implications for Advanced Forecasting

| EDA finding | Recommended modelling approach |
|---|---|
| Strong daily seasonality | Investigate SARIMA with seasonal period 24 |
| Weekly demand patterns | Test lag-168 features and weekly seasonal effects |
| Changing seasonal demand | Include month and day-of-year features |
| Weekday-weekend differences | Include day-type and hour interactions |
| Strong demand persistence | Test lagged demand and rolling statistics |
| Extreme summer demand | Evaluate peak-demand errors separately |
| Possible weather sensitivity | Consider historically available weather forecasts |
| Nonstationarity not yet established | Conduct stationarity and differencing diagnostics |
| EIA publication timing unverified | Keep EIA forecasts as retrospective benchmarks |

### Planned models

The project will compare five forecasting approaches:

1. Seasonal Naive
2. SARIMA
3. Prophet
4. XGBoost
5. LightGBM

All models will use the same forecasting origin, horizon, chronological splits, and evaluation framework.



## 10. Limitations

The analysis has several limitations.

1. **Weather relationships:** Temperature and other meteorological variables have not yet been incorporated.
2. **Holiday effects:** Public holidays and exceptional events have not been modelled separately.
3. **Stationarity:** Formal stationarity and differencing diagnostics remain outstanding.
4. **Historical forecast availability:** EIA forecast publication timestamps were not available in the extracted dataset.
5. **Seasonal evaluation coverage:** The validation and test periods do not provide full coverage of winter and summer extremes.
6. **Demand revisions:** Historical EIA observations may have been revised before extraction.
7. **Peak threshold:** The training-derived 90th-percentile threshold may identify different proportions of peak hours across seasons.

These limitations will inform subsequent modelling and interpretation.



## 11. Week 1 Completion Summary

| Component | Status |
|---|---|
| ERCOT data ingestion | Complete |
| Data auditing | Complete |
| Training-data completeness | 100% |
| Exploratory analysis | Complete |
| Chronological splitting | Complete |
| Seasonal naive baselines | Complete |
| Automated evaluation tests | 20 passed |
| Validation scorecard | Generated |
| EIA publication timing | Limitation documented |
| Final test evaluation | Reserved |

### Overall conclusion

The Week 1 analysis establishes a reliable foundation for electricity demand forecasting.

The training dataset contains 22,871 continuous hourly observations with no missing values.

Demand exhibits strong daily seasonality, changing seasonal profiles, and substantial variation between low-demand and peak-demand conditions.

The 24-hour seasonal naive model provides the strongest operationally constrained baseline evaluated so far, achieving a validation MAE of approximately 1,789 MWh.

The archived EIA day-ahead forecasts provide a useful retrospective reference but cannot currently be treated as verified midnight-available forecasts.

The project is ready to proceed to advanced time series modelling while preserving the established validation and testing boundaries.


## 12. References and Project Outputs

### Data sources

- [EIA Hourly Electric Grid Monitor](https://www.eia.gov/electricity/gridmonitor/about)
- [EIA Open Data API](https://www.eia.gov/opendata/v1/)
- [EIA API Documentation](https://www.eia.gov/opendata/documentation.php)

### Project files

| File | Purpose |
|---|---|
| `src/eda.py` | Exploratory time series analysis |
| `src/evaluation.py` | Forecast evaluation framework |
| `tests/test_evaluation.py` | Automated evaluation tests |
| `reports/eda.png` | Exploratory analysis plots |
| `reports/demand_summary.csv` | Descriptive statistics |
| `reports/validation_scorecard.csv` | Validation forecasting results |
| `reports/eda_report.md` | This report |

