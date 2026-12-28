# ERCOT Demand: Exploratory Data Analysis

**Date:** 2026-12-29
**Data:** EIA-930 hourly actual demand (`D`) for ERCO, ingestion run `20261228T171528Z`
**Period analysed:** training block only, local days 2024-01-01 to 2026-08-10 (22,871 hours)
**Code:** `src/eda.py`; jump checks in `eda.ipynb`

Validation and test data were not used for the statistics or plots in this report. EIA timestamps mark the end of each hour, so calendar fields use the hour's start in `America/Chicago`.

## 1. Summary

- Demand has a strong daily cycle whose shape changes with the season.
- Weekday and weekend demand differ mainly in the morning.
- The largest hourly changes and highest values show no evidence of data errors. No observations were removed.
- Winter spikes and summer record levels are the main modelling risks.

## 2. Demand statistics (MWh)

| Statistic | Value |
|---|---:|
| Mean | 55,018 |
| Standard deviation | 10,655 |
| Minimum | 36,190 |
| 1st percentile | 38,440 |
| 10th percentile | 43,285 |
| Median | 52,500 |
| 90th percentile (peak threshold) | 71,557 |
| 99th percentile | 82,244 |
| Maximum | 91,075 |

The distribution is right-skewed: the mean is above the median, with a long tail of high-demand hours.

## 3. Patterns

![EDA plots](eda.png)

**Daily cycle.** Autocorrelation over the last eight training weeks is about 0.94 at lag 24 and declines to about 0.75 at lag 168, with no separate weekly bump. This window is summer only, so it may not describe other seasons.

**Season.** Summer months have one large late-afternoon peak. Some winter months have both a morning and an evening peak.

**Week.** Mean demand differs little between days. Weekend demand is about 4,000 MWh lower around 06:00 to 08:00 local time, with a smaller gap later in the day.

**Over time.** Daily mean demand was highest in summer 2026. Sharp winter spikes appear in the series, possibly from cold weather. Temperature data has not been examined.

## 4. Extreme values and jumps

**Highest hours.** The ten highest values are all from late July 2026. The maximum, 91,075 MWh, was in the hour ending 18:00 local time on 22 July 2026. EIA reports this as a record 91.1 GW peak ([Today in Energy](https://www.eia.gov/todayinenergy/detail.php?id=67906)).

**Lowest hours.** The ten lowest values are early-morning hours in February to April 2024.

**Largest hourly changes.** These reach about 5,800 MWh. Two windows were compared with EIA's day-ahead forecast (`DF`):

| Window | Observation |
|---|---|
| 22 July 2026 | The forecast rises about as steeply as actual demand. |
| 9 June 2025 | The forecast also falls, more evenly. Actual demand drops later and faster, then returns close to the forecast. |

Only these two windows were inspected. The cause of the June drop is not established.

## 5. Implications for modelling

| Finding | Action |
|---|---|
| Strong 24-hour cycle | Seasonal period 24 for SARIMA; 24-hour lags for tree models |
| Shape changes by season | Include month or day-of-year features |
| Weekend morning gap | Include hour together with weekday or weekend flag |
| Winter spikes | Report as a risk; consider forecast temperature later |
| Right-skewed demand | Report peak-hour error alongside overall MAE |

## 6. Limitations

- Holiday effects, stationarity and weather relationships have not been tested.
- The test block (6 October to 30 November 2026) does not cover summer peaks or mid-winter cold.
- The peak threshold comes from all training seasons, so peak hours will be unevenly spread across evaluation blocks.
- EIA data may be revised after the ingestion date.