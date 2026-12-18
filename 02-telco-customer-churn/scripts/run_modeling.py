"""
End-to-end modelling run.

    python scripts/run_modeling.py                # defaults
    python scripts/run_modeling.py --tune         # add hyper-parameter search

Reads  data/processed/telco_customer_churn_model_data.csv
Writes reports/*.csv and models/final_model.joblib
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.evaluation import ClassificationEvaluator as Ev            # noqa: E402
from src.feature_engineering import drop_redundant_features         # noqa: E402
from src.modeling import (                                          # noqa: E402
    build_models, cross_validate_models, make_cv, out_of_fold_proba,
    prepare_train_test, save_model, tune_model,
)
from src.reporting import BusinessReportGenerator as Report         # noqa: E402

# ---- BUSINESS ASSUMPTIONS: replace with real company figures ----------
OFFER_COST = 50.0        # cost of one retention offer
CUSTOMER_VALUE = 800.0   # revenue kept if a churner is saved
SUCCESS_RATE = 0.30      # share of contacted churners who stay
# -----------------------------------------------------------------------


def main(tune: bool):
    data_path = ROOT / "data" / "processed" / \
        "telco_customer_churn_model_data.csv"
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "models").mkdir(exist_ok=True)

    df = pd.read_csv(data_path)
    y = df["churn"].astype(int)
    X = drop_redundant_features(df.drop(columns="churn"))
    print(f"Features after removing redundant columns: {X.shape[1]}")

    X_train, X_test, y_train, y_test = prepare_train_test(X, y)
    cv = make_cv()
    models = build_models()

    # 1) Compare with cross-validation (train data only) -----------------
    cv_table = cross_validate_models(models, X_train, y_train, cv)
    print("\n5-fold CV on training data (threshold 0.5):")
    print(cv_table.round(3).to_string())
    cv_table.to_csv(ROOT / "reports" / "cv_comparison.csv")

    # 2) Optional tuning ---------------------------------------------------
    fitted = {}
    for name, model in models.items():
        if tune:
            best, params, score = tune_model(model, name, X_train, y_train, cv)
            print(f"Tuned {name}: CV AUC {score:.3f}  {params}")
            models[name] = best

    # 3) Threshold per model from OUT-OF-FOLD train probabilities ----------
    rows, thresholds = {}, {}
    for name, model in models.items():
        oof = out_of_fold_proba(model, X_train, y_train, cv)
        thr, _ = Ev.select_threshold_by_profit(
            y_train, oof, OFFER_COST, CUSTOMER_VALUE, SUCCESS_RATE
        )
        thresholds[name] = thr

        model.fit(X_train, y_train)
        fitted[name] = model
        res = Ev.evaluate_model(model, X_test, y_test, threshold=thr)
        rows[name] = res

    test_table = Ev.compare_models(rows, sort_by="ROC-AUC")
    print("\nHeld-out test results (threshold = max expected profit on train OOF):")
    print(test_table.round(3).to_string())
    test_table.to_csv(ROOT / "reports" / "model_performance.csv")

    # 4) Final model: simplest model within 1 std of the best CV AUC ------
    best_auc = cv_table["roc_auc_mean"].max()
    best_std = cv_table.loc[cv_table["roc_auc_mean"].idxmax(), "roc_auc_std"]
    simplicity = ["Logistic Regression", "Random Forest",
                  "Gradient Boosting", "XGBoost"]
    best_name = next(
        n for n in simplicity
        if n in cv_table.index
        and cv_table.loc[n, "roc_auc_mean"] >= best_auc - best_std
    )
    final = fitted[best_name]
    thr = thresholds[best_name]
    print(f"\nFinal model: {best_name}  |  threshold = {thr:.2f}")
    print(Ev.classification_report_text(final, X_test, y_test, thr))
    save_model(final, ROOT / "models" / "final_model.joblib",
               threshold=thr, feature_names=X.columns)

    # 5) Business impact from real predictions -----------------------------
    proba = final.predict_proba(X_test)[:, 1]
    impact = Report.calculate_business_impact(
        y_test, proba, thr, OFFER_COST, CUSTOMER_VALUE, SUCCESS_RATE
    )
    print("\nBusiness impact on test set (illustrative assumptions):")
    for k, v in impact.items():
        print(f"  {k}: {v}")
    pd.Series(impact).to_csv(ROOT / "reports" / "business_impact.csv",
                             header=["value"])

    # 6) Interpretation (logistic regression) -------------------------------
    # Two columns cannot be read separately from the others:
    #  * num_additional_services = exact sum of the six add-on "Yes" columns
    #  * monthlycharges is almost fully determined by the services held
    # They do not hurt prediction, but they make coefficients unstable, so
    # the interpretation model leaves them out (same as notebook 07).
    interp_cols = [c for c in X.columns
                   if c not in ("num_additional_services", "monthlycharges")]
    lr_interp = build_models()["Logistic Regression"].fit(
        X_train[interp_cols].astype(float), y_train
    )
    coefs = Report.create_logistic_feature_importance(lr_interp, interp_cols)
    coefs.to_csv(ROOT / "reports" / "lr_coefficients.csv", index=False)
    print("\nTop 10 LR coefficients (interpretation model):")
    print(coefs.head(10)[["Feature", "Coefficient",
                          "Odds_Ratio_per_SD"]].round(3).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--tune", action="store_true")
    main(ap.parse_args().tune)