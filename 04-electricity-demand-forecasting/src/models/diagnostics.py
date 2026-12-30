from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pandas as pd
from statsmodels.tsa.stattools import adfuller, kpss
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from src.evaluation import load_series, make_splits, training_data, ROOT
 
def main():
    train = training_data(load_series('D'), make_splits()).dropna()
    # Restrict diagnostic plot to recent 90 days to keep it readable.
    recent = train.tail(24 * 90)
    variants = {'level': recent, 'diff_1': recent.diff().dropna(),
                'diff_24': recent.diff(24).dropna()}
    rows = []
    fig, axes = plt.subplots(3, 3, figsize=(13, 10))
    for i, (name, series) in enumerate(variants.items()):
        adf_p = adfuller(series, autolag='AIC', result_object=False)[1]
        try:
            kpss_p = kpss(series, regression='c', nlags='auto', result_object=False)[1]
        except ValueError:
            kpss_p = float('nan')
        rows.append({'series': name, 'adf_p': adf_p, 'kpss_p': kpss_p})
        series.plot(ax=axes[i, 0], title=name)
        plot_acf(series, lags=168, ax=axes[i, 1])
        plot_pacf(series, lags=48, ax=axes[i, 2], method='ywm')
    out = ROOT / 'reports'; out.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(out / 'stationarity_tests.csv', index=False)
    fig.tight_layout(); fig.savefig(out / 'stationarity.png', dpi=140)
    plt.close(fig)
    print(pd.DataFrame(rows).to_string(index=False))
 
if __name__ == '__main__':
    main()
