# src/evaluation.py
"""
Evaluation utilities for binary churn models.
"""

import numpy as np
import pandas as pd

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    fbeta_score,
    roc_auc_score,
    average_precision_score,
    classification_report,
)


def predict_proba_1(model, X):
    """Probability of the positive class (churn = 1)."""
    if not hasattr(model, "predict_proba"):
        raise AttributeError(
            f"{type(model).__name__} has no predict_proba(); "
            "AUC and threshold tuning need probabilities."
        )
    return model.predict_proba(X)[:, 1]


class ClassificationEvaluator:
    """Utilities for evaluating classification models."""

    # ------------------------------------------------------------------
    # Core metrics
    # ------------------------------------------------------------------
    @staticmethod
    def evaluate_scores(y_true, y_proba, threshold=0.5):
        """Metrics from probabilities at a chosen decision threshold."""
        y_true = np.asarray(y_true).astype(int)
        y_pred = (np.asarray(y_proba) >= threshold).astype(int)

        return {
            "Threshold": threshold,
            "Accuracy": accuracy_score(y_true, y_pred),
            "Precision": precision_score(y_true, y_pred, zero_division=0),
            "Recall": recall_score(y_true, y_pred),
            "F1 Score": f1_score(y_true, y_pred),
            "F2 Score": fbeta_score(y_true, y_pred, beta=2),
            "ROC-AUC": roc_auc_score(y_true, y_proba),     # probabilities!
            "PR-AUC": average_precision_score(y_true, y_proba),
        }

    @staticmethod
    def evaluate_model(model, X_test, y_test, threshold=0.5):
        """Evaluate a fitted model at a given threshold."""
        proba = predict_proba_1(model, X_test)
        return ClassificationEvaluator.evaluate_scores(
            y_test, proba, threshold
        )

    @staticmethod
    def classification_report_text(model, X_test, y_test, threshold=0.5):
        proba = predict_proba_1(model, X_test)
        return classification_report(
            y_test, (proba >= threshold).astype(int)
        )

    @staticmethod
    def compare_models(results_dict, sort_by="ROC-AUC"):
        return (
            pd.DataFrame(results_dict)
            .T
            .sort_values(by=sort_by, ascending=False)
        )

    # ------------------------------------------------------------------
    # Threshold selection
    # ------------------------------------------------------------------
    @staticmethod
    def threshold_table(y_true, y_proba, grid=None):
        """Precision / recall / F1 / F2 / #flagged at many thresholds."""
        if grid is None:
            grid = np.round(np.arange(0.05, 0.96, 0.01), 2)

        y_true = np.asarray(y_true).astype(int)
        rows = []
        for t in grid:
            pred = (y_proba >= t).astype(int)
            rows.append({
                "threshold": t,
                "flagged": int(pred.sum()),
                "precision": precision_score(y_true, pred, zero_division=0),
                "recall": recall_score(y_true, pred),
                "f1": f1_score(y_true, pred),
                "f2": fbeta_score(y_true, pred, beta=2),
            })
        return pd.DataFrame(rows)

    @staticmethod
    def select_threshold(y_true, y_proba, metric="f2"):
        """
        Threshold that maximises `metric` ('f1' or 'f2').
        F2 weights recall twice as much as precision.

        IMPORTANT: call this on out-of-fold / validation probabilities
        from the TRAINING data, never on the test set.
        """
        table = ClassificationEvaluator.threshold_table(y_true, y_proba)
        best = table.loc[table[metric].idxmax()]
        return float(best["threshold"]), table

    @staticmethod
    def profit_table(
        y_true,
        y_proba,
        offer_cost,
        customer_value,
        success_rate,
        grid=None,
    ):
        """
        Expected profit of contacting every customer whose churn
        probability >= threshold.

            profit = (churners reached * success_rate * customer_value)
                     - (customers contacted * offer_cost)

        offer_cost, customer_value and success_rate are BUSINESS
        ASSUMPTIONS: replace them with real figures.
        """
        if grid is None:
            grid = np.round(np.arange(0.05, 0.96, 0.01), 2)

        y_true = np.asarray(y_true).astype(int)
        rows = []
        for t in grid:
            flagged = y_proba >= t
            n_flagged = int(flagged.sum())
            tp = int((flagged & (y_true == 1)).sum())
            profit = (
                tp * success_rate * customer_value
                - n_flagged * offer_cost
            )
            rows.append({
                "threshold": t,
                "flagged": n_flagged,
                "churners_reached": tp,
                "recall": tp / max(int(y_true.sum()), 1),
                "precision": tp / max(n_flagged, 1),
                "expected_profit": profit,
            })
        return pd.DataFrame(rows)

    @staticmethod
    def select_threshold_by_profit(
        y_true, y_proba, offer_cost, customer_value, success_rate
    ):
        table = ClassificationEvaluator.profit_table(
            y_true, y_proba, offer_cost, customer_value, success_rate
        )
        best = table.loc[table["expected_profit"].idxmax()]
        return float(best["threshold"]), table