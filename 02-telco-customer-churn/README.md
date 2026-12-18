# Telco Customer Churn Prediction

Predict which telecom customers are likely to leave, explain why, and turn the model into a retention campaign with an estimated business impact.

**Data:** IBM Telco Customer Churn sample dataset (7,043 customers, 21 columns, 26.5 % churn).
**Stack:** Python, pandas, scikit-learn, XGBoost, matplotlib, seaborn.

## Results

- **Models:** logistic regression, random forest, gradient boosting and XGBoost all reach a cross-validated ROC-AUC of about 0.84 to 0.85, so they are statistically tied. Logistic regression is the final model because it is the simplest and its coefficients can be explained to the business.
- **Threshold matters more than model choice.** At the default 0.5 threshold the model finds only about half of the churners. Choosing the threshold from expected campaign profit lifts recall to about 85 %, at the cost of more false alarms.

| Decision threshold | Recall | Precision |
|---|---|---|
| 0.50 (default) | about 0.55 | about 0.64 |
| about 0.21 (profit-based) | about 0.85 | about 0.48 |

- **Business impact:** computed on held-out customers. The cost inputs (offer cost, customer value, save rate) are **illustrative assumptions**; a sensitivity grid shows how the result changes with them.

## Key Findings

- **New customers** (first 12 months) churn at about 47 % and make up over half of all churners.
- **Month-to-month contracts** churn at about 43 %, against 3 % on two-year contracts, and hold about 89 % of churners.
- **Fiber optic** customers churn at about 42 % against 19 % for DSL; the gap remains after controlling for other features.
- **Electronic-check payers** churn at about 45 %, against 17 % for other methods.
- Higher churn in high-charge bands is mostly a fiber optic effect, not a price effect.

All findings are associations in observational data. Recommended actions (onboarding, contract incentives, autopay offers) are hypotheses to test with a control group.

## Approach

1. **Clean:** fix `TotalCharges` blanks, standardise column names (notebooks 01-02).
2. **Explore:** churn rates by segment (notebook 03).
3. **Engineer features:** tenure groups, charge bands, add-on service count. The data is split first, and cut points are learned on training rows only (notebook 04).
4. **Model:** stratified 80/20 split, five-fold cross-validation, scaling inside a pipeline (notebook 05).
5. **Evaluate:** ROC-AUC from predicted probabilities; decision threshold chosen on out-of-fold training predictions, then evaluated once on the test set (notebook 06).
6. **Recommend:** signed coefficients, odds ratios in original units, measured segment profiles and business impact (notebook 07).

Redundant features (`totalcharges`, duplicate dummies) are removed before modelling because they distort coefficients without helping prediction.

## Project Structure

```text
├── data/
│   ├── raw_data/          # original dataset (not committed)
│   ├── clean_data/        # output of notebook 02
│   └── processed/         # model-ready table from notebook 04
├── notebooks/             # 01 understanding ... 07 business recommendations
├── scripts/run_modeling.py  # end-to-end modelling run
├── src/                   # data_cleaning, eda, feature_engineering, modeling,
│                          # evaluation, reporting, visualization*, utils
├── models/                # final_model.joblib (model + threshold + feature order)
├── reports/               # metrics, coefficients, segment profiles, business report
└── requirements.txt
```

## How to Run

```bash
pip install -r requirements.txt
```

1. Download the dataset and save it as `data/raw_data/Telco-Customer-Churn.csv`.
2. Run notebooks `01` to `04` in order. Notebook 04 writes `data/processed/telco_customer_churn_model_data.csv`.
3. Either run `python scripts/run_modeling.py` (add `--tune` for hyper-parameter search), or run notebooks `05` to `07` in order. Notebook 07 needs the outputs of notebook 06.

## Limitations

- One public dataset; no time dimension, so the model is not validated on future customers.
- Business figures depend on assumed costs and a 30 % save rate; measure the true save rate with a pilot and control group before relying on the money estimates.
- The data is observational: associations such as "long contracts go with low churn" do not prove that changing a customer's contract will change their behaviour.
