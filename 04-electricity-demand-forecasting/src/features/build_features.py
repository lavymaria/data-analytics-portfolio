import numpy as np
import pandas as pd
import holidays

from src.evaluation import (
    ROOT,
    HORIZONS,
    load_series,
    make_splits,
    history,
    target_times,
    target_matrix,
)

from config import settings


US_HOLIDAYS = holidays.US(
    years=range(2024, 2028)
)


def available_history(series, origin):
    """
    Return only demand observations available
    at the forecast publication cutoff.
    """

    cutoff = origin - pd.Timedelta(
        hours=settings.PUBLICATION_LAG_HOURS
    )

    seen = history(series, origin)
    seen = seen.loc[seen.index <= cutoff]

    if seen.empty:
        raise ValueError(
            f"No published history for origin {origin}"
        )

    if seen.index[-1] != cutoff:
        raise ValueError(
            f"Missing cutoff observation at {cutoff}"
        )

    tail = seen.tail(168)

    if len(tail) < 168:
        raise ValueError(
            f"Insufficient history for {origin}"
        )

    if tail.isna().any():
        raise ValueError(
            f"Missing demand values near {origin}"
        )

    expected = pd.date_range(
        end=cutoff,
        periods=168,
        freq="h",
        tz="UTC",
    )

    if not tail.index.equals(expected):
        raise ValueError(
            f"Non-consecutive hourly history for {origin}"
        )

    return seen


def features_at_origin(series, origin):
    """
    Build 24 feature rows for one forecast origin.
    """

    seen = available_history(series, origin)

    cutoff = origin - pd.Timedelta(
        hours=settings.PUBLICATION_LAG_HOURS
    )

    tail = seen.tail(168)

    targets = target_times(origin)

    local = targets.tz_convert(
        settings.LOCAL_TIMEZONE
    )

    rows = []

    for horizon, target, loc in zip(
        HORIZONS,
        targets,
        local,
    ):

        def safe_target_lag(lag):
            source = target - pd.Timedelta(
                hours=lag
            )

            if source <= cutoff:
                return float(
                    seen.get(source, np.nan)
                )

            return np.nan

        rows.append({
            "origin_utc": origin,
            "target_utc": target,
            "horizon": int(horizon),

            "hour": loc.hour,
            "weekday": loc.dayofweek,
            "month": loc.month,
            "dayofyear": loc.dayofyear,

            "weekend": int(
                loc.dayofweek >= 5
            ),

            "holiday_us": int(
                loc.date() in US_HOLIDAYS
            ),

            "origin_lag_0": float(
                seen.iloc[-1]
            ),

            "origin_lag_1": float(
                seen.iloc[-2]
            ),

            "origin_lag_2": float(
                seen.iloc[-3]
            ),

            "origin_lag_3": float(
                seen.iloc[-4]
            ),

            "target_lag_24":
                safe_target_lag(24),

            "target_lag_168":
                safe_target_lag(168),

            "roll_mean_24": float(
                tail.tail(24).mean()
            ),

            "roll_max_24": float(
                tail.tail(24).max()
            ),

            "roll_mean_168": float(
                tail.mean()
            ),

            "roll_max_168": float(
                tail.max()
            ),
        })

    return pd.DataFrame(rows)


def build(series, origins):
    """
    Build features for multiple forecast origins.
    """

    frames = [
        features_at_origin(series, origin)
        for origin in origins
    ]

    if not frames:
        raise ValueError(
            "No valid forecasting origins supplied."
        )

    result = pd.concat(
        frames,
        ignore_index=True
    )

    for col in [
        "target_lag_24",
        "target_lag_168",
    ]:

        result[col + "_available"] = (
            result[col].notna().astype(int)
        )

        result[col] = result[col].fillna(
            result["origin_lag_0"]
        )

    return result


def main():

    series = load_series("D")
    splits = make_splits()

    out = ROOT / "data" / "processed"

    out.mkdir(
        parents=True,
        exist_ok=True
    )

    for block in [
        "train",
        "validation",
    ]:

        origins = splits[block]

        valid = []

        for origin in origins:

            try:
                available_history(
                    series,
                    origin
                )

                valid.append(origin)

            except ValueError as error:
                print(
                    f"Skipping {origin}: {error}"
                )

        valid = pd.DatetimeIndex(valid)

        if len(valid) == 0:
            raise ValueError(
                f"No valid origins in {block}"
            )

        X = build(series, valid)

        y = target_matrix(
            series,
            valid
        ).to_numpy().ravel()

        if len(y) != len(X):
            raise ValueError(
                "Feature and target row counts differ."
            )

        X["target_value"] = y

        path = (
            out /
            f"features_{block}.parquet"
        )

        X.to_parquet(
            path,
            index=False
        )

        print(
            block,
            X.shape,
            path
        )


if __name__ == "__main__":
    main()
