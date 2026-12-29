"""Exploratory analysis of ERCOT demand, training period only.

Run from anywhere: python src/eda.py
EIA timestamps are hour-ending, so calendar fields use (timestamp - 1 hour).
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from statsmodels.graphics.tsaplots import plot_acf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config import settings



REPORTS = ROOT / "reports"
REPORTS.mkdir(exist_ok=True)

# ---- Load -------------------------------------------------------------
path = ROOT / "data" / "processed" / f"{settings.BALANCING_AUTHORITY}_D_audited.parquet"
df = pd.read_parquet(path)

# value_numeric, not value: "value" is the raw API field
s = (df.loc[~df["invalid_value"]]
       .set_index("timestamp_utc")["value_numeric"]
       .sort_index())

local_start = (s.index - pd.Timedelta(hours=1)).tz_convert(settings.LOCAL_TIMEZONE)
local_day = local_start.tz_localize(None).normalize()

# ---- Training period only ---------------------------------------------

from src.evaluation import make_splits, training_data

splits = make_splits()

# Use exactly the same training observations as evaluation.py
training_series = training_data(s, splits)

train = pd.DataFrame({
    "demand": training_series
})

# EIA timestamps are hour-ending.
# Shift back one hour for calendar feature extraction.
local = (
    train.index - pd.Timedelta(hours=1)
).tz_convert(settings.LOCAL_TIMEZONE)

train["hour"] = local.hour
train["weekday"] = local.dayofweek
train["month"] = local.month
train["weekend"] = local.dayofweek >= 5

print(
    "Training period:",
    train.index.min(),
    "to",
    train.index.max()
)

print("Training hours:", len(train))

# ---- Tables -----------------------------------------------------------
summary = train["demand"].describe(percentiles=[0.01, 0.1, 0.5, 0.9, 0.99])
summary.to_csv(REPORTS / "demand_summary.csv")
print(summary.round(0))

# Unusual values to inspect (not to delete)
change = train["demand"].asfreq("h").diff()
print("\nLargest hourly changes (MWh):")
print(change.loc[change.abs().nlargest(10).index])
print("\nHighest hours:")
print(train["demand"].nlargest(10))
print("\nLowest hours:")
print(train["demand"].nsmallest(10))

# ---- Plots ------------------------------------------------------------
fig, ax = plt.subplots(3, 2, figsize=(14, 12))

train["demand"].resample("D").mean().plot(ax=ax[0, 0], title="Daily mean demand")

train.groupby(["month", "hour"])["demand"].mean().unstack("month").plot(
    ax=ax[0, 1], title="Hourly profile by month", cmap="viridis")
ax[0, 1].legend(title="Month", ncol=3, fontsize=7)

train.groupby(["hour", "weekend"])["demand"].mean().unstack("weekend").rename(
    columns={False: "Weekday", True: "Weekend"}).plot(
    ax=ax[1, 0], title="Weekday vs weekend")

train.groupby("weekday")["demand"].mean().plot(
    kind="bar", ax=ax[1, 1], title="Mean by weekday (0 = Mon)")

recent = train["demand"].asfreq("h").tail(24 * 56)
if recent.notna().all():
    plot_acf(recent, lags=24 * 8, ax=ax[2, 0], marker=None)
    ax[2, 0].set_title("ACF, last 8 training weeks")
else:
    ax[2, 0].text(0.1, 0.5, "Gaps in last 8 weeks: pick a complete segment")

train["demand"].plot(kind="hist", bins=60, ax=ax[2, 1], title="Distribution")

fig.tight_layout()
fig.savefig(REPORTS / "eda.png", dpi=150)
plt.close(fig)
print("\nSaved plots and summary to", REPORTS)
