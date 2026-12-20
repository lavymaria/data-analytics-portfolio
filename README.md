# Data Analytics Portfolio

End-to-end analytics projects built with Python, SQL, Power BI and Tableau: data pipelines, statistical analysis, predictive modelling, forecasting and dashboards. Each project has its own README with methods, results and limitations.

## About Me

I'm **Lavender Wakasa**, a data analyst based in Nairobi, Kenya, with a mathematics and business education background and hands-on experience in business reporting, SQL analysis and dashboard development. I'm interested in remote data analyst, BI reporting and freelance analytics work.

- LinkedIn: [linkedin.com/in/lavenderwakasa](https://www.linkedin.com/in/lavenderwakasa
- Email: lavenderwakasa2@gmail.com

## Projects at a Glance

| Project | Question or goal | Tools | Headline result | Status |
|---|---|---|---|---|
| [NYC Taxi Analytics](./nyc-taxi-dashboard) | What drives demand and revenue across NYC yellow-taxi trips? | Python, PostgreSQL, SQL, Power BI | 74.8M trips (about $2.11bn) analysed; revenue per trip up about 7% year on year while trips fell 2% | Complete, with known issues documented |
| [Telco Customer Churn](./telco-customer-churn) | Which customers will leave, and what should the business do about it? | Python, scikit-learn, XGBoost | Four models tied at ROC-AUC of about 0.84–0.85; a profit-based threshold lifts recall from about 55% to about 85% | Complete |
| [Internet, Education & GDP Growth in Africa](./01-world-bank-analysis) | Do internet usage and secondary enrollment explain GDP growth across African countries? | Python, pandas, statsmodels | R² = 0.015: almost no explanatory power, an informative null result | Complete, improvements planned |
| [Electricity Demand Forecasting](./electricity-demand-forecasting) | Can we forecast hourly electricity demand 24 hours ahead, and which model does it best? | Python, PostgreSQL, Tableau | Results to follow | In progress |

## 1. NYC Taxi Analytics

An end-to-end pipeline over NYC TLC yellow-taxi trips (Jan 2025 – Sep 2026): Python ETL → PostgreSQL → SQL cleaning and reporting views → Power BI dashboard.

- Loads monthly files with a load log, so reruns skip files already loaded.
- Six reporting views feed a four-page dashboard: executive summary, hourly demand, geography and monthly trends.
- Findings include an evening demand peak (18:00), Manhattan generating 77% of revenue, and rising revenue per trip.
- Known issues (an outlier cut-off that may understate airport revenue, and some implausible tip rates) are documented in the project README.

**Skills shown:** ETL, SQL view design, data cleaning rules, KPI dashboards, metric definitions.

## 2. Telco Customer Churn

A churn prediction project on the IBM Telco dataset (7,043 customers, 26.5% churn), taken from analysis through to a retention recommendation.

- Compared logistic regression, random forest, gradient boosting and XGBoost with cross-validation; chose logistic regression for its explainability.
- Picked the decision threshold by expected campaign profit rather than the default 0.5.
- Identified the highest-risk segments: new customers, month-to-month contracts, fiber optic and electronic-check payers.
- Business figures rely on stated assumptions and are shown with a sensitivity grid.

**Skills shown:** classification, model evaluation, threshold selection, feature engineering without leakage, communicating results to the business.

## 3. Internet Usage, Education and Economic Growth in Africa (2000–2024)

A statistical analysis of World Bank WDI data for 54 African countries (1,309 observations in the regression).

- Internet usage and secondary enrollment explain only about 1.5% of the variation in annual GDP growth.
- The project documents its limitations openly: heavy imputation of enrollment data, pooled OLS on panel data and outlier influence.
- Planned improvements include robust standard errors, fixed-effects panel regression and sensitivity checks.

**Skills shown:** data collection and cleaning, EDA, correlation and OLS regression, model diagnostics, honest reporting of null results.

## 4. Electricity Demand Forecasting and Energy Consumption Analytics *(in progress)*

A 24-hour-ahead forecasting project using EIA hourly demand data for one balancing authority.

- **Models compared:** Seasonal Naive, SARIMA, Prophet, XGBoost and LightGBM.
- **Validation:** rolling-origin backtesting, with MAE as the primary metric.
- **Data layer:** PostgreSQL for aggregates, with a Tableau dashboard to present results.
- **Deliverables:** GitHub README and written report.

**Skills to be shown:** time-series forecasting, time-aware validation, model comparison, dashboarding.

## Skills Across the Portfolio

| Area | Tools and techniques |
|---|---|
| Programming and databases | Python (pandas, NumPy, scikit-learn, XGBoost, statsmodels, SciPy), SQL, PostgreSQL |
| BI and visualization | Power BI, Tableau, Matplotlib, Seaborn |
| Statistics and modelling | Hypothesis testing, correlation, OLS regression, classification, time-series forecasting |
| Data engineering basics | ETL pipelines, data cleaning and validation, analytical SQL views |
| Workflow | Git/GitHub, Jupyter, VS Code |

## Repository Structure

```text
data-analytics-portfolio/
├── 01-world-bank-analysis/
├── 02-nyc-taxi-dashboard/
├── 03-telco-customer-churn/
├── 04-electricity-demand-forecasting/
└── README.md
```

## How to Explore

Each project folder contains its own README with setup instructions and a description of the notebooks, scripts and outputs. Start with the project README, then the notebooks or SQL in numeric order.
