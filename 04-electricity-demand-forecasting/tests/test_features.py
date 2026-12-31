import numpy as np
import pandas as pd
from src.features.build_features import features_at_origin
 
def test_future_changes_do_not_change_features():
    idx = pd.date_range('2026-01-01', periods=24*20, freq='h', tz='UTC')
    s = pd.Series(40000.0 + np.arange(len(idx)), index=idx)
    origin = pd.Timestamp('2026-01-15 06:00', tz='UTC')
    original = features_at_origin(s, origin)
    altered = s.copy()
    altered.loc[origin - pd.Timedelta(hours=1):] = -99999
    changed = features_at_origin(altered, origin)
    pd.testing.assert_frame_equal(original, changed)
 
def test_24_horizons_have_unique_targets():
    idx = pd.date_range('2026-01-01', periods=24*20, freq='h', tz='UTC')
    s = pd.Series(np.arange(len(idx), dtype=float), index=idx)
    origin = pd.Timestamp('2026-01-15 06:00', tz='UTC')
    frame = features_at_origin(s, origin)
    assert len(frame) == 24
    assert frame['target_utc'].is_unique
    assert frame['horizon'].tolist() == list(range(1, 25))
