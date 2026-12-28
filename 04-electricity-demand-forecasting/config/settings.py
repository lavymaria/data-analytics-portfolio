"""
Electricity Demand Forecasting
Central project configuration.
"""

# ---------------------------------
# Project information
# ---------------------------------

PROJECT_NAME = "Electricity Demand Forecasting"

DATA_SOURCE = "EIA"

BALANCING_AUTHORITY = "ERCO"

# ---------------------------------
# Time configuration
# ---------------------------------

TIMEZONE = "UTC"

LOCAL_TIMEZONE = "America/Chicago"

START_DATE = "2024-01-01T00:00:00Z"

# Last local operating day in the study. Frozen so the splits never move.
END_DATE_LOCAL = "2026-11-30"

# Assumed delay before an hour's demand is visible to the forecaster.
# Not yet verified against EIA publication times.
PUBLICATION_LAG_HOURS = 2

FORECAST_ORIGIN_LOCAL_HOUR = 0

FORECAST_HORIZON = 24

# ---------------------------------
# Data splitting
# ---------------------------------

VALIDATION_DAYS = 56

TEST_DAYS = 56

# ---------------------------------
# Evaluation criteria
# ---------------------------------

PEAK_QUANTILE = 0.90

SUCCESS_MAE_IMPROVEMENT = 0.10

# ---------------------------------
# API configuration
# ---------------------------------

API_PAGE_SIZE = 5000

# ---------------------------------
# Units
# ---------------------------------

UNIT = "MW"

# ---------------------------------
# Forecasting models
# ---------------------------------

MODELS = [
    "Seasonal Naive",
    "SARIMA",
    "Prophet",
    "XGBoost",
    "LightGBM"
]