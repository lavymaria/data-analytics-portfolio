# src/visualization_additions.py
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    PrecisionRecallDisplay,
    RocCurveDisplay,
)


def plot_signed_coefficients(importance_df, top_n=12,
                             title="Logistic Regression drivers of churn"):
    """Bars right of zero raise churn odds; left of zero lower them."""
    top = importance_df.head(top_n).sort_values("Coefficient")
    colors = ["#c0392b" if c > 0 else "#2e86c1"
              for c in top["Coefficient"]]

    plt.figure(figsize=(9, 6))
    plt.barh(top["Feature"], top["Coefficient"], color=colors)
    plt.axvline(0, color="black", linewidth=0.8)
    plt.xlabel("Coefficient (log-odds per 1 SD)")
    plt.title(title)
    plt.tight_layout()
    plt.show()


def plot_roc_comparison(fitted_models, X_test, y_test):
    """ROC curves of several fitted models on one axis."""
    fig, ax = plt.subplots(figsize=(7, 6))
    for name, model in fitted_models.items():
        RocCurveDisplay.from_estimator(model, X_test, y_test,
                                       name=name, ax=ax)
    ax.plot([0, 1], [0, 1], "k--", linewidth=0.8)
    ax.set_title("ROC curves (test set)")
    plt.tight_layout()
    plt.show()


def plot_precision_recall_comparison(fitted_models, X_test, y_test):
    fig, ax = plt.subplots(figsize=(7, 6))
    for name, model in fitted_models.items():
        PrecisionRecallDisplay.from_estimator(model, X_test, y_test,
                                              name=name, ax=ax)
    ax.set_title("Precision-recall curves (test set)")
    plt.tight_layout()
    plt.show()


def plot_confusion_at_threshold(y_true, y_proba, threshold, title=""):
    pred = (np.asarray(y_proba) >= threshold).astype(int)
    ConfusionMatrixDisplay.from_predictions(
        y_true, pred, display_labels=["Stay", "Churn"], cmap="Blues"
    )
    plt.title(title or f"Confusion matrix (threshold = {threshold:.2f})")
    plt.tight_layout()
    plt.show()


def plot_threshold_tradeoff(threshold_table, chosen=None):
    plt.figure(figsize=(8, 5))
    plt.plot(threshold_table["threshold"], threshold_table["recall"],
             label="Recall")
    plt.plot(threshold_table["threshold"], threshold_table["precision"],
             label="Precision")
    plt.plot(threshold_table["threshold"], threshold_table["f2"],
             label="F2")
    if chosen is not None:
        plt.axvline(chosen, color="grey", linestyle="--",
                    label=f"chosen = {chosen:.2f}")
    plt.xlabel("Decision threshold")
    plt.legend()
    plt.title("Precision / recall trade-off")
    plt.tight_layout()
    plt.show()