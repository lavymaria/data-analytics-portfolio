import numpy as np
import pandas as pd

from statsmodels.tsa.statespace.sarimax import SARIMAX
from prophet import Prophet
from xgboost import XGBRegressor
from lightgbm import LGBMRegressor


# ------------------------------------------
# 1. Generate synthetic hourly demand data
# ------------------------------------------

rng = np.random.default_rng(42)

n = 24 * 21

t = np.arange(n)

y = (
    100
    + 10 * np.sin(2 * np.pi * t / 24)
    + rng.normal(0, 1, n)
)

print("\nSynthetic observations:", len(y))


# ------------------------------------------
# 2. Test SARIMAX
# ------------------------------------------

fit = SARIMAX(
    y,
    order=(1, 0, 0),
    seasonal_order=(0, 0, 0, 0)
).fit(disp=False)

print("\nSARIMAX:", fit.forecast(2))


# ------------------------------------------
# 3. Test Prophet
# ------------------------------------------

df = pd.DataFrame({
    "ds": pd.date_range(
        "2024-01-01",
        periods=n,
        freq="h"
    ),
    "y": y
})

prophet_model = Prophet(
    daily_seasonality=True,
    weekly_seasonality=False,
    yearly_seasonality=False
)

prophet_model.fit(df)

predictions = prophet_model.predict(df.tail(2))

print(
    "\nProphet:",
    predictions[["yhat"]].to_numpy().ravel()
)


# ------------------------------------------
# 4. Create machine learning features
# ------------------------------------------

X = np.column_stack([
    np.sin(2 * np.pi * t / 24),
    np.cos(2 * np.pi * t / 24)
])


# ------------------------------------------
# 5. Test XGBoost and LightGBM
# ------------------------------------------

models = [
    XGBRegressor(
        n_estimators=10,
        n_jobs=2,
        tree_method="hist"
    ),

    LGBMRegressor(
        n_estimators=10,
        n_jobs=2,
        verbosity=-1
    )
]

for model in models:

    model.fit(X, y)

    predictions = model.predict(X[-2:])

    print(
        f"\n{type(model).__name__}:",
        predictions
    )


print("\nAll four modelling libraries passed the smoke test.")
