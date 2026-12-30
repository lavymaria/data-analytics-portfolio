# ERCO Electricity Demand: Stationarity and Correlation Diagnostics

**Project:** Electricity Demand Forecasting and Energy Consumption Analytics  
**Stage:** Pre-SARIMA diagnostics  
**Prepared:** 30 December 2026  
**Data examined:** Most recent 90 days of training observations (approximately 2,160 hourly values before differencing); the supplied plot spans approximately May–August 2026.  
**Inputs:** `reports/stationarity.png`, `reports/stationarity_tests.csv`  
**Script:** `src/models/diagnostics.py`

## 1. Objective

Assess stationarity, serial dependence, and daily seasonality in ERCO hourly electricity demand before selecting SARIMA candidates. The diagnostic script compares the original demand series (`level`), first differences (`diff_1`), and 24-hour seasonal differences (`diff_24`).

## 2. Methods

- **ADF test:** Null hypothesis is a unit root. A small p-value rejects the unit-root null.
- **KPSS test (`regression='c'`):** Null hypothesis is level stationarity. A small p-value rejects level stationarity.
- **ACF:** Displays correlation with prior hourly observations; recurring peaks at multiples of 24 indicate daily periodicity.
- **PACF:** Displays conditional lag relationships; significant spikes can inform, but do not uniquely determine, AR orders.
- **First difference:** `y[t] - y[t-1]`.
- **Seasonal difference:** `y[t] - y[t-24]`.

The diagnostics were calculated on the **training portion**, avoiding test-set leakage. Significance tests are guides, not proof of stationarity, especially for a strongly seasonal series.

## 3. Statistical results

| Series | ADF p-value | KPSS reported p-value | Assessment at 5% |
|---|---:|---:|---|
| Original (`level`) | 0.028401142997194675 | 0.01 | ADF rejects unit root, KPSS rejects level stationarity: conflicting evidence. |
| First difference (`diff_1`) | 6.137533302601392e-14 | 0.10 | ADF rejects unit root; KPSS does not reject level stationarity. |
| Seasonal difference (`diff_24`) | 2.4323805773169934e-11 | 0.10 | ADF rejects unit root; KPSS does not reject level stationarity. |

**KPSS reporting limitation:** The accompanying `InterpolationWarning` states that the test statistic falls outside the lookup-table range. Thus `0.01` is a **lower bound** (actual p-value smaller) and `0.10` is an **upper reporting bound** (actual p-value larger), not exact estimates.

## 4. Visual findings

### 4.1 Original demand (`level`)
- Demand shows strong within-day oscillations and a generally higher level toward late July and August than in the earlier part of the displayed window.
- The ACF has prominent recurring peaks near lags 24, 48, 72, 96, 120, 144 and 168, consistent with a 24-hour cycle.
- PACF shows strong short-lag dependence and features near the daily seasonal lag.
- The original series should not be assumed level-stationary despite its ADF p-value below 0.05.

### 4.2 First difference (`diff_1`)
- Changes in consecutive hourly observations fluctuate around zero.
- Strong daily periodic peaks remain in the ACF, so first differencing alone does **not** remove daily dependence.
- ADF and KPSS are consistent with stationarity, but this does not mean the series is uncorrelated.

### 4.3 Seasonal difference (`diff_24`)
- Comparing each hour with the same hour on the previous day substantially reduces the repeating daily oscillation.
- The ACF no longer has the original series' pronounced recurring positive peaks, although substantial short-lag and other dependence remains.
- PACF shows strong short-lag dependence and a noticeable feature near lag 24.
- Both tests are consistent with stationarity under the specifications used.

**Overall finding:** The 24-hour seasonal structure is prominent. Seasonal differencing is a promising preprocessing choice, but remaining autocorrelation must be modeled and checked through residual diagnostics.

## 5. SARIMA implications and candidate experiments

Use seasonal period **s = 24** as a first candidate for hourly daily seasonality. Start with a compact, comparable set of models:

| Candidate | Specification | Rationale |
|---|---|---|
| A | SARIMA(1,0,1)(1,1,1,24) | Seasonal differencing only; prioritize as a baseline candidate. |
| B | SARIMA(1,1,1)(1,0,1,24) | Ordinary differencing only; benchmark whether seasonal differencing is needed. |
| C | SARIMA(1,1,1)(1,1,1,24) | Both differences; test cautiously for over-differencing. |

These orders are **hypotheses for evaluation, not parameters established by the plots**. Consider simpler neighboring AR/MA orders if computational cost is high. Do not select on AIC alone.

## 6. Validation plan

1. Keep training, validation and test periods strictly chronological; do not use future values in fitting or preprocessing.
2. Use the project's existing rolling-origin splits and forecast horizon to compare candidates against the seasonal-naive baseline.
3. Report out-of-sample MAE, RMSE and other project-standard metrics; inspect errors by forecast horizon and hour of day.
4. Examine residual time plots and residual ACF; use Ljung–Box diagnostics at sensible daily/weekly lags, accounting for fitted parameters.
5. Check for excessive differencing and unstable model fits. Prefer a simpler model if forecast performance is comparable.
6. Investigate weekly effects (168-hour cycle), weekday/weekend differences and seasonal/weather effects. A single seasonal period of 24 does not fully capture all weekly structure.

## 7. Reproducibility and caveats

- Diagnostic script: `python -m src.models.diagnostics` from the project root.
- Outputs: `reports/stationarity_tests.csv` and `reports/stationarity.png`.
- `FutureWarning` messages from `statsmodels` concern forthcoming result-object defaults, not failed tests; explicit `result_object=False` preserves tuple indexing in versions that support this option.
- The 90-day window captures recent dynamics but may not represent the entire training history or annual patterns.
- The visual increase in demand could be related to seasonal conditions, but the plots alone do not establish causation.
- ACF/PACF are descriptive; their apparent significance is affected by sample size, serial dependence and multiple inspected lags.

## 8. Decision before SARIMA

**Proceed to SARIMA candidate evaluation with daily period `s=24`, prioritizing seasonal differencing (`D=1`) as an initial hypothesis.** Compare against first-differenced and combined-differenced alternatives using time-ordered out-of-sample performance and residual checks. No final SARIMA order is selected yet.
