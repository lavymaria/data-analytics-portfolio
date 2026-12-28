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

# Last local day of the study window (latest complete month). Move to settings.py.
END_DATE_LOCAL = pd.Timestamp("2026-11-30")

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
holdout_days = settings.VALIDATION_DAYS + settings.TEST_DAYS
first_validation_day = END_DATE_LOCAL - pd.Timedelta(days=holdout_days - 1)
first_day = pd.Timestamp(settings.START_DATE[:10])
keep = (local_day >= first_day) & (local_day < first_validation_day)

train = pd.DataFrame({"demand": s[keep]})
local = local_start[keep]
train["hour"] = local.hour
train["weekday"] = local.dayofweek      # 0 = Monday
train["month"] = local.month
train["weekend"] = local.dayofweek >= 5

print("Training days:", local_day[keep].min().date(), "to", local_day[keep].max().date())
print("Training hours:", len(train))

# ---- Tables -----------------------------------------------------------
summary = train["demand"].describe(percentiles=[0.01, 0.1, 0.5, 0.9, 0.99])
summary.to_csv(REPORTS / "demand_summary.csv")
print(summary.round(0))

# Unusual values to inspect (not to delete)
change = s.asfreq("h").diff()[s[keep].index]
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


def load(kind):
    df = pd.read_parquet(f"data/processed/ERCO_{kind}_audited.parquet")
    return df.set_index("timestamp_utc")["value_numeric"]

both = pd.DataFrame({"actual": load("D"), "forecast": load("DF")})
for day in ["2026-07-22", "2025-06-09"]:
    t = pd.Timestamp(day, tz="UTC")
    both.loc[t - pd.Timedelta("1D"): t + pd.Timedelta("2D")].plot(title=day)
plt.show()