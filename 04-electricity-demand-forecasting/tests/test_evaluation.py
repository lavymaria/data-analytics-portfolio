"""
Unit tests for the electricity forecasting evaluation framework.

These tests use synthetic data only.

Run from project root:
    python -m pytest tests/test_evaluation.py -v
"""

import numpy as np
import pandas as pd
import pytest

from src.evaluation import (
    complete_origins,
    history,
    make_splits,
    mase_scale,
    metrics,
    peak_threshold,
    score,
    seasonal_naive,
    target_matrix,
    target_times,
    training_data,
)


# ============================================================
# TEST FIXTURES
# ============================================================

def hourly():
    """Generate synthetic hourly observations."""

    index = pd.date_range(
        "2026-01-01",
        "2026-12-31",
        freq="h",
        tz="UTC",
    )

    return pd.Series(
        np.arange(len(index), dtype=float),
        index=index,
    )


# ============================================================
# 1. METRIC TESTS
# ============================================================

def test_known_error():

    actual = np.full((2, 24), 100.0)
    predicted = actual + 10

    result = metrics(
        actual,
        predicted,
        scale=5,
        threshold=90,
    )

    assert result["MAE"] == pytest.approx(10)
    assert result["RMSE"] == pytest.approx(10)
    assert result["bias"] == pytest.approx(10)
    assert result["WAPE"] == pytest.approx(0.1)
    assert result["MASE"] == pytest.approx(2)
    assert result["n_peak_hours"] == 48


def test_no_peak_hours():

    actual = np.full((1, 24), 100.0)

    result = metrics(
        actual,
        actual,
        scale=1,
        threshold=200,
    )

    assert result["peak_MAE"] is None
    assert result["n_peak_hours"] == 0


def test_zero_mase_scale_raises():

    actual = np.full((1, 24), 100.0)

    with pytest.raises(ValueError):
        metrics(
            actual,
            actual,
            scale=0,
            threshold=90,
        )


def test_zero_wape_denominator_raises():

    actual = np.zeros((1, 24))
    predicted = np.ones((1, 24))

    with pytest.raises(ValueError):
        metrics(
            actual,
            predicted,
            scale=1,
            threshold=90,
        )


def test_nonfinite_predictions_raise():

    actual = np.full((1, 24), 100.0)
    predicted = actual.copy()

    predicted[0, 5] = np.nan

    with pytest.raises(ValueError):
        metrics(
            actual,
            predicted,
            scale=1,
            threshold=90,
        )


def test_invalid_peak_threshold_raises():

    actual = np.full((1, 24), 100.0)

    with pytest.raises(ValueError):
        metrics(
            actual,
            actual,
            scale=1,
            threshold=np.nan,
        )


# ============================================================
# 2. CHRONOLOGICAL SPLIT TESTS
# ============================================================

def test_frozen_split_dates():

    splits = make_splits(
        end_date="2026-11-30",
        validation_days=56,
        test_days=56,
        start_date="2024-01-01",
    )

    local = {
        key: origins.tz_convert("America/Chicago")
        for key, origins in splits.items()
    }

    assert str(local["train"][-1].date()) == "2026-08-10"
    assert str(local["validation"][0].date()) == "2026-08-11"
    assert str(local["test"][0].date()) == "2026-10-06"

    assert len(splits["validation"]) == 56
    assert len(splits["test"]) == 56


def test_training_excludes_validation_boundary():

    series = hourly()

    splits = make_splits(
        end_date="2026-06-30",
        validation_days=14,
        test_days=14,
        start_date="2026-01-01",
    )

    train = training_data(series, splits)

    validation_start = splits["validation"][0]

    assert train.index.max() < validation_start

    assert validation_start not in train.index


def test_invalid_split_lengths_raise():

    with pytest.raises(ValueError):
        make_splits(
            end_date="2026-06-30",
            validation_days=0,
            test_days=14,
            start_date="2026-01-01",
        )


# ============================================================
# 3. PUBLICATION LAG TESTS
# ============================================================

def test_history_respects_lag():

    origin = pd.Timestamp(
        "2026-03-01 06:00",
        tz="UTC",
    )

    seen = history(
        hourly(),
        origin,
        lag_hours=2,
    )

    assert seen.index[-1] == (
        origin - pd.Timedelta(hours=2)
    )


def test_negative_publication_lag_raises():

    origin = pd.Timestamp(
        "2026-03-01 06:00",
        tz="UTC",
    )

    with pytest.raises(ValueError):
        history(
            hourly(),
            origin,
            lag_hours=-1,
        )


def test_naive_ignores_unpublished_values():

    series = hourly()

    origins = pd.DatetimeIndex([
        pd.Timestamp(
            "2026-03-01 06:00",
            tz="UTC",
        )
    ])

    changed = series.copy()

    changed.loc[
        origins[0] - pd.Timedelta(hours=1):
    ] = -1

    for season in (24, 168):

        original = seasonal_naive(
            series,
            origins,
            season,
            lag_hours=2,
        )

        modified = seasonal_naive(
            changed,
            origins,
            season,
            lag_hours=2,
        )

        pd.testing.assert_frame_equal(
            original,
            modified,
        )


# ============================================================
# 4. MISSING DATA TESTS
# ============================================================

def test_missing_actuals_are_skipped():

    series = hourly()

    origins = pd.date_range(
        "2026-03-01 06:00",
        periods=3,
        freq="D",
        tz="UTC",
    )

    predictions = target_matrix(
        series,
        origins,
    )

    series.loc[
        origins[1] + pd.Timedelta(hours=5)
    ] = np.nan

    assert len(
        complete_origins(series, origins)
    ) == 2

    result = score(
        series,
        predictions,
        scale=1,
        threshold=0,
    )

    assert result["n_origins"] == 2


def test_missing_prediction_raises():

    series = hourly()

    origins = pd.date_range(
        "2026-03-01 06:00",
        periods=2,
        freq="D",
        tz="UTC",
    )

    predictions = target_matrix(
        series,
        origins,
    )

    predictions.iloc[0, 0] = np.nan

    with pytest.raises(ValueError):
        score(
            series,
            predictions,
            scale=1,
            threshold=0,
        )


def test_duplicate_forecast_origins_raise():

    series = hourly()

    origin = pd.Timestamp(
        "2026-03-01 06:00",
        tz="UTC",
    )

    origins = pd.DatetimeIndex([
        origin,
        origin,
    ])

    predictions = target_matrix(
        series,
        origins,
    )

    with pytest.raises(ValueError):
        score(
            series,
            predictions,
            scale=1,
            threshold=0,
        )


# ============================================================
# 5. DAYLIGHT SAVING TIME TESTS
# ============================================================

def test_dst_spring_forward():

    splits = make_splits(
        end_date="2026-03-15",
        validation_days=3,
        test_days=3,
        start_date="2026-03-01",
    )

    origins = pd.DatetimeIndex(
        np.concatenate([
            splits["train"].to_numpy(),
            splits["validation"].to_numpy(),
            splits["test"].to_numpy(),
        ]),
        tz="UTC",
    )

    local = origins.tz_convert("America/Chicago")

    march_8 = origins[
        local.date == pd.Timestamp("2026-03-08").date()
    ][0]

    march_9 = origins[
        local.date == pd.Timestamp("2026-03-09").date()
    ][0]

    # Spring-forward local midnights are 23 elapsed hours apart.
    assert (
        march_9 - march_8
    ) == pd.Timedelta(hours=23)

    # Each forecast still has 24 elapsed hourly targets.
    targets = target_times(march_8)

    assert len(targets) == 24
    assert targets.is_unique


def test_dst_fall_back():

    splits = make_splits(
        end_date="2026-11-08",
        validation_days=3,
        test_days=3,
        start_date="2026-10-25",
    )

    origins = pd.DatetimeIndex(
        np.concatenate([
            splits["train"].to_numpy(),
            splits["validation"].to_numpy(),
            splits["test"].to_numpy(),
        ]),
        tz="UTC",
    )

    local = origins.tz_convert("America/Chicago")

    november_1 = origins[
        local.date == pd.Timestamp("2026-11-01").date()
    ][0]

    november_2 = origins[
        local.date == pd.Timestamp("2026-11-02").date()
    ][0]

    # Fall-back local midnights are 25 elapsed hours apart.
    assert (
        november_2 - november_1
    ) == pd.Timedelta(hours=25)

    targets = target_times(november_1)

    assert len(targets) == 24
    assert targets.is_unique


# ============================================================
# 6. TRAINING CONSTANT TESTS
# ============================================================

def test_mase_scale_positive():

    series = hourly()

    scale = mase_scale(
        series,
        season=24,
    )

    assert scale > 0
    assert np.isfinite(scale)


def test_constant_series_mase_raises():

    index = pd.date_range(
        "2026-01-01",
        periods=200,
        freq="h",
        tz="UTC",
    )

    series = pd.Series(
        100.0,
        index=index,
    )

    with pytest.raises(ValueError):
        mase_scale(
            series,
            season=24,
        )


def test_invalid_peak_quantile_raises():

    series = hourly()

    with pytest.raises(ValueError):
        peak_threshold(
            series,
            quantile=1.5,
        )