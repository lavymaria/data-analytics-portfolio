"""Synthetic data only: these tests check code behaviour, not results."""
import numpy as np
import pandas as pd
import pytest

from src.evaluation import (complete_origins, history, make_splits, metrics,
                            score, seasonal_naive, target_matrix)


def hourly():
    index = pd.date_range("2026-01-01", "2026-06-30", freq="h", tz="UTC")
    return pd.Series(np.arange(len(index), dtype=float), index=index)


def test_known_error():
    a = np.full((2, 24), 100.0)
    m = metrics(a, a + 10, scale=5, threshold=90)
    assert m["MAE"] == 10 and m["RMSE"] == 10 and m["bias"] == 10
    assert m["WAPE"] == pytest.approx(0.1)
    assert m["MASE"] == 2
    assert m["n_peak_hours"] == 48


def test_no_peak_hours():
    a = np.full((1, 24), 100.0)
    assert metrics(a, a, scale=1, threshold=200)["peak_MAE"] is None


def test_frozen_split_dates():
    s = make_splits("2026-11-30", 56, 56, "2024-01-01")
    local = {k: v.tz_convert("America/Chicago") for k, v in s.items()}
    assert str(local["train"][-1].date()) == "2026-08-10"
    assert str(local["validation"][0].date()) == "2026-08-11"
    assert str(local["test"][0].date()) == "2026-10-06"
    assert len(s["validation"]) == len(s["test"]) == 56


def test_history_respects_lag():
    origin = pd.Timestamp("2026-03-01 06:00", tz="UTC")
    seen = history(hourly(), origin, lag_hours=2)
    assert seen.index[-1] == origin - pd.Timedelta(hours=2)


def test_naive_ignores_unpublished_values():
    series = hourly()
    origins = pd.DatetimeIndex([pd.Timestamp("2026-03-01 06:00", tz="UTC")])
    changed = series.copy()
    changed.loc[origins[0] - pd.Timedelta(hours=1):] = -1
    for season in (24, 168):
        pd.testing.assert_frame_equal(
            seasonal_naive(series, origins, season, lag_hours=2),
            seasonal_naive(changed, origins, season, lag_hours=2))


def test_missing_actuals_are_skipped():
    series = hourly()
    origins = pd.date_range("2026-03-01 06:00", periods=3, freq="D", tz="UTC")
    predictions = target_matrix(series, origins)
    series.loc[origins[1] + pd.Timedelta(hours=5)] = np.nan
    assert len(complete_origins(series, origins)) == 2
    assert score(series, predictions, 1, 0)["n_origins"] == 2


def test_missing_prediction_raises():
    series = hourly()
    origins = pd.date_range("2026-03-01 06:00", periods=2, freq="D", tz="UTC")
    predictions = target_matrix(series, origins)
    predictions.iloc[0, 0] = np.nan
    with pytest.raises(ValueError):
        score(series, predictions, 1, 0)
