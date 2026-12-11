# Internet Usage, Education and Economic Growth in Africa (2000–2024)

A Python analysis of World Bank data asking whether internet penetration and secondary school enrollment help explain annual GDP growth across 54 African countries.

## Headline finding

**Internet usage and secondary enrollment explain almost none of the year-to-year variation in GDP growth** (R² = 0.015, n = 1,309). Enrollment has no statistically significant relationship with growth (p = 0.12), and internet usage has a very small negative coefficient that should not be read as an effect. The two indicators are, however, strongly related to each other (r = 0.62), which reflects how closely countries' digital and educational development move together.

Annual GDP growth is volatile and is driven by factors this model does not include (commodity prices, conflict, policy changes, global shocks), so a null result for slow-moving development indicators is plausible and informative.

## Research question

> To what extent are internet usage and secondary school enrollment associated with GDP growth across African countries?

The analysis is associational. It does not establish causation.

## Data

- **Source:** World Bank World Development Indicators (WDI), bulk CSV download.
- **Coverage:** 54 African countries, annual data, 2000–2024.
- **Final dataset:** 1,334 country-year rows (54 countries × 25 years = 1,350, less 16 rows with no data for any indicator).
- **Regression sample:** 1,309 rows (25 rows dropped because one country has no enrollment data in any year).

| Variable | WDI code | Description |
|---|---|---|
| `GDP_Growth` | NY.GDP.MKTP.KD.ZG | GDP growth (annual %) |
| `Internet_Usage` | IT.NET.USER.ZS | Individuals using the Internet (% of population) |
| `Secondary_Enrollment` | SE.SEC.ENRR | School enrollment, secondary (% gross) |
| `Country Name`, `Country Code`, `Year` | – | Identifiers |

### Data quality and imputation

- Missing values before cleaning: roughly 3% for GDP growth, 4% for internet usage and **about 45% for secondary enrollment**.
- Gaps were filled with linear interpolation within each country, then forward and backward fill at the ends of each series. This means roughly 570 enrollment values (about 43% of rows) are estimates, not observations.
- Gross enrollment ratios can exceed 100% (the maximum here is 122%) because they include students outside the official age group.

## Methods

1. **Collection (`01_data_collection.ipynb`):** load the WDI CSV files, merge series and country metadata, filter to African countries by ISO code, and check indicator availability and missingness by year.
2. **Cleaning (`02_data_cleaning.ipynb`):** reshape wide to long, convert types, pivot indicators to columns (renamed by indicator code), interpolate within countries and check for duplicates.
3. **EDA (`03_exploratory_data_analysis.ipynb`):** distributions, boxplots, country rankings, yearly averages and country trend comparisons.
4. **Statistical analysis (`04_statistical_analysis.ipynb`):** Pearson correlations, multiple OLS regression and residual diagnostics.

## Exploratory findings

| Variable | Mean | Median | Min | Max |
|---|---|---|---|---|
| GDP growth (%) | 4.00 | 4.32 | −50.3 | 86.8 |
| Internet usage (%) | 16.9 | 7.6 | 0.006 | 91.2 |
| Secondary enrollment (%) | 48.4 | 43.6 | 3.3 | 122.1 |

- **Highest average internet usage:** Seychelles (48.9%), Morocco (47.5%), Mauritius (39.1%), Tunisia (39.1%) and South Africa (37.8%).
- **Highest average secondary enrollment:** Libya (99.5%), Algeria (93.2%), South Africa (92.2%), Mauritius (88.7%) and Tunisia (86.2%).
- **Highest average GDP growth:** Ethiopia (8.4%), Rwanda (7.4%), Equatorial Guinea (6.8%), Djibouti (6.5%) and Somalia (6.4%).
- Internet usage is strongly right-skewed (median 7.6% versus mean 16.9%), reflecting rapid recent adoption.
- GDP growth has a few extreme country-years (about −50% and +87%) that heavily influence the regression diagnostics.

The countries with the highest internet usage and enrollment are not the fastest-growing economies.

## Correlation analysis

| Pair | Pearson r | p-value |
|---|---|---|
| Internet usage vs secondary enrollment | **0.620** | < 0.001 |
| GDP growth vs internet usage | −0.116 | < 0.001 |
| GDP growth vs secondary enrollment | −0.106 | < 0.001 |

With over 1,300 rows, even very small correlations are statistically significant. The two correlations with GDP growth are weak (about 1% of variance each).

## Regression analysis

Model: `GDP_Growth = β₀ + β₁·Internet_Usage + β₂·Secondary_Enrollment + ε` (pooled OLS, n = 1,309)

| Term | Coefficient | Std. error | p-value | 95% CI |
|---|---|---|---|---|
| Intercept | 5.020 | 0.378 | < 0.001 | 4.28 to 5.76 |
| Internet usage | −0.025 | 0.011 | 0.019 | −0.046 to −0.004 |
| Secondary enrollment | −0.013 | 0.009 | 0.120 | −0.030 to 0.004 |

**Model fit:** R² = 0.015, adjusted R² = 0.014, F = 10.16 (p < 0.001).

**Interpretation**

- The model as a whole is statistically distinguishable from "no relationship", but it explains only about 1.5% of the variation in GDP growth.
- A 10-point higher internet usage rate is associated with about 0.25 percentage points lower growth, which is economically negligible. With heavy-tailed residuals (below), this small p-value is fragile.
- Enrollment is not significantly related to growth once internet usage is included.

### Diagnostics

| Check | Result | Reading |
|---|---|---|
| Durbin-Watson | 1.81 | No strong first-order autocorrelation in row order. Rows are ordered by country then year, so this does not replace a proper panel treatment. |
| Jarque-Bera | 99,909 (p < 0.001) | Residuals are strongly non-normal. |
| Skew / kurtosis | 1.04 / 45.7 | Very heavy tails from a handful of extreme observations. |
| Condition number | 129 | No severe multicollinearity (VIF ≈ 1.6 given r = 0.62 between predictors). |
| Actual vs predicted | Predictions confined to about 1.5–5% | The model cannot reproduce the observed range of growth (−50% to +87%). |

## Limitations

- **Pooled OLS on panel data:** 54 countries observed over 25 years are treated as independent observations. Country-level and year-level effects are ignored.
- **Heavy imputation:** about 43% of enrollment values are interpolated, which makes enrollment smoother than the underlying reality and overstates the effective sample size.
- **Outliers:** a few extreme growth observations dominate the residuals. No robustness check has been run yet.
- **Mismatched variable types:** GDP growth is a volatile rate, while internet usage and enrollment are slow-moving levels with strong upward trends.
- **Omitted variables:** income level, investment, trade, inflation, governance, conflict and commodity dependence are all absent.
- **Association, not causation:** reverse causality and common trends cannot be ruled out.

## Planned improvements

- Heteroskedasticity-robust standard errors (HC3) and a rerun excluding or winsorising extreme growth values.
- Panel regression with country and year fixed effects and country-clustered standard errors.
- Smoother outcome: 5-year average growth with lagged or initial-period predictors.
- Sensitivity analysis using only observed (non-imputed) enrollment values.
- Additional controls: GDP per capita level, investment, trade openness, inflation and a COVID-year indicator.

## Repository structure

```text
01-world-bank-analysis/
├── data/
│   ├── raw_data/          # WDI CSV files and africa_data.csv
│   └── cleaned_data/      # africa_data_cleaned.csv
├── notebooks/
│   ├── 01_data_collection.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_exploratory_data_analysis.ipynb
│   └── 04_statistical_analysis.ipynb
├── reports/
│   └── Portfolio_Project_Report.docx
├── visuals/               # figures exported from the notebooks
└── README.md
```

## How to run

1. Download the WDI bulk CSV files from the World Bank Data Catalog and place them in `data/raw_data/`.
2. Install dependencies: `pandas`, `numpy`, `matplotlib`, `seaborn`, `scipy`, `statsmodels`.
3. Run the notebooks in numeric order (01 → 04).

## Tools

Python, pandas, NumPy, Matplotlib, Seaborn, SciPy, statsmodels, Jupyter, VS Code.

## Author

**Lavender Wakasa** – Data Analyst
