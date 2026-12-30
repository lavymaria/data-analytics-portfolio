
from pathlib import Path
import time
import numpy as np
import pandas as pd

from src.evaluation import (
    ROOT, HORIZONS, load_series, make_splits, training_data,
    mase_scale, peak_threshold, complete_origins, target_matrix,
    seasonal_naive, metrics,
)
from src.models.sarima import run_candidate

# Frozen using validation data only. Do not change after viewing test scores.
ORDER = (1, 0, 0)
SEASONAL_ORDER = (0, 1, 1, 24)


def common_test_origins(series, test_origins):
    """Require complete targets and both publication-aware naive forecasts."""
    eligible = complete_origins(series, test_origins)
    baselines = {
        'seasonal_naive_24': seasonal_naive(series, test_origins, season=24),
        'seasonal_naive_168': seasonal_naive(series, test_origins, season=168),
    }
    for predictions in baselines.values():
        valid = predictions.index[np.isfinite(predictions.to_numpy(dtype=float)).all(axis=1)]
        eligible = eligible.intersection(valid)
    if eligible.empty:
        raise ValueError('No common complete test origins for SARIMA and baselines')
    return eligible.sort_values(), baselines


def main():
    series = load_series('D')
    splits = make_splits()
    train = training_data(series, splits)
    # Preserve original training-only constants, as in validation.
    scale = mase_scale(train)
    threshold = peak_threshold(train)
    origins, baselines = common_test_origins(series, splits['test'])
    actual = target_matrix(series, origins)
    if not np.isfinite(actual.to_numpy(dtype=float)).all():
        raise ValueError('Incomplete actual test targets')

    out = ROOT / 'reports'
    out.mkdir(parents=True, exist_ok=True)
    records = []
    for name, predictions in baselines.items():
        aligned = predictions.loc[origins, HORIZONS]
        result = metrics(actual.to_numpy(), aligned.to_numpy(), scale, threshold)
        records.append({'name': name, 'order': '', 'seasonal_order': '',
                        'fit_seconds': 0.0, 'update_seconds': 0.0,
                        'total_seconds': 0.0, 'n_refits': 0,
                        'n_converged': 0, 'all_converged': True,
                        'mean_AIC': np.nan, **result})

    start = time.perf_counter()
    predictions, diagnostics = run_candidate(series, origins, ORDER, SEASONAL_ORDER)
    elapsed = time.perf_counter() - start
    if not predictions.index.equals(origins) or not predictions.columns.equals(pd.Index(HORIZONS)):
        raise ValueError('SARIMA prediction alignment differs from test targets')
    if not diagnostics['all_converged']:
        raise RuntimeError('A SARIMA test refit did not converge; investigate before reporting scores')
    name = f'sarima_{ORDER}_{SEASONAL_ORDER}'.replace(' ', '')
    pred_path = out / 'sarima_frozen_test_predictions.csv'
    predictions.to_csv(pred_path, index_label='origin_utc')
    result = metrics(actual.to_numpy(), predictions.to_numpy(), scale, threshold)
    records.append({'name': name, 'order': str(ORDER),
                    'seasonal_order': str(SEASONAL_ORDER),
                    'total_seconds': elapsed, **diagnostics, **result})

    scores = pd.DataFrame(records).sort_values('MAE')
    score_path = out / 'sarima_test_scorecard.csv'
    scores.to_csv(score_path, index=False)
    print('\nFROZEN SARIMA TEST SCORECARD')
    print(scores[['name', 'MAE', 'RMSE', 'MASE', 'peak_MAE',
                  'daily_peak_MAE', 'peak_timing_hit_rate',
                  'all_converged', 'total_seconds']].round(3).to_string(index=False))
    print(f'Common test origins: {len(origins)} of {len(splits["test"])}')
    print(f'Saved predictions: {pred_path.resolve()}')
    print(f'Saved scorecard: {score_path.resolve()}')
    print('Test set is for final assessment only; do not retune on these results.')


if __name__ == '__main__':
    main()
