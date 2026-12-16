"""
src/modeling.py

Functions and classes for training, evaluating,
and comparing customer churn prediction models.

Training, cross-validation, tuning and persistence for churn models.

Design choices
--------------
* Scaling lives INSIDE a sklearn Pipeline, so it is always fitted on the
  training fold only and can never be forgotten at prediction time.
* Models are compared with stratified K-fold CV (mean +/- std), not a
  single train/test split.
* Probabilities (not hard labels) drive AUC and threshold selection.
"""

# =====================================================
# Imports
# =====================================================


import joblib
import pandas as pd

from sklearn.base import clone
from sklearn.ensemble import (
    GradientBoostingClassifier,
    RandomForestClassifier,
)
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import (
    RandomizedSearchCV,
    StratifiedKFold,
    cross_val_predict,
    cross_validate,
    train_test_split,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

try:
    from xgboost import XGBClassifier
    XGBOOST_AVAILABLE = True
except ImportError:
    XGBOOST_AVAILABLE = False


RANDOM_STATE = 42


def make_cv(n_splits=5, random_state=RANDOM_STATE):
    return StratifiedKFold(
        n_splits=n_splits, shuffle=True, random_state=random_state
    )


def prepare_train_test(X, y, test_size=0.2, random_state=RANDOM_STATE):
    """Stratified train/test split."""
    return train_test_split(
        X, y,
        test_size=test_size,
        stratify=y,
        random_state=random_state,
    )


# ----------------------------------------------------------------------
# Model definitions
# ----------------------------------------------------------------------
def build_models(random_state=RANDOM_STATE, class_weight=None):
    """
    Return {name: unfitted estimator}.

    class_weight="balanced" gives LR / RF a recall boost at training
    time. Threshold tuning (see evaluation.py) works for every model
    and is the more general lever.
    """
    models = {
        "Logistic Regression": Pipeline([
            ("scaler", StandardScaler()),
            ("model", LogisticRegression(
                max_iter=2000,
                class_weight=class_weight,
                random_state=random_state,
            )),
        ]),
        "Random Forest": RandomForestClassifier(
            n_estimators=300,
            max_depth=8,
            min_samples_leaf=5,
            class_weight=class_weight,
            random_state=random_state,
            n_jobs=-1,
        ),
        "Gradient Boosting": GradientBoostingClassifier(
            random_state=random_state
        ),
    }

    if XGBOOST_AVAILABLE:
        models["XGBoost"] = XGBClassifier(
            n_estimators=300,
            learning_rate=0.05,
            max_depth=3,
            subsample=0.8,
            colsample_bytree=0.8,
            eval_metric="logloss",
            random_state=random_state,
            n_jobs=-1,
        )

    return models


def param_distributions():
    """Small, sensible search spaces for RandomizedSearchCV."""
    return {
        "Logistic Regression": {
            "model__C": [0.01, 0.03, 0.1, 0.3, 1, 3, 10],
        },
        "Random Forest": {
            "max_depth": [4, 6, 8, 10, None],
            "min_samples_leaf": [1, 3, 5, 10, 20],
            "max_features": ["sqrt", 0.3, 0.5],
        },
        "Gradient Boosting": {
            "n_estimators": [100, 200, 300],
            "learning_rate": [0.02, 0.05, 0.1],
            "max_depth": [2, 3, 4],
            "subsample": [0.7, 0.85, 1.0],
        },
        "XGBoost": {
            "n_estimators": [200, 300, 500],
            "learning_rate": [0.02, 0.05, 0.1],
            "max_depth": [2, 3, 4],
            "subsample": [0.7, 0.85, 1.0],
            "colsample_bytree": [0.6, 0.8, 1.0],
        },
    }


# ----------------------------------------------------------------------
# Cross-validation, tuning, out-of-fold probabilities
# ----------------------------------------------------------------------
def cross_validate_models(models, X, y, cv=None):
    """Mean +/- std of AUC / recall / precision / F1 at threshold 0.5."""
    cv = cv or make_cv()
    scoring = ["roc_auc", "recall", "precision", "f1"]

    rows = {}
    for name, model in models.items():
        res = cross_validate(
            clone(model), X, y, cv=cv, scoring=scoring, n_jobs=1
        )
        row = {}
        for metric in scoring:
            vals = res[f"test_{metric}"]
            row[f"{metric}_mean"] = vals.mean()
            row[f"{metric}_std"] = vals.std()
        rows[name] = row

    return pd.DataFrame(rows).T.sort_values(
        "roc_auc_mean", ascending=False
    )


def tune_model(model, name, X, y, cv=None, n_iter=15,
               random_state=RANDOM_STATE):
    """Randomised search optimising ROC-AUC. Returns best estimator."""
    space = param_distributions()[name]
    cv = cv or make_cv()

    search = RandomizedSearchCV(
        clone(model),
        param_distributions=space,
        n_iter=min(n_iter, _grid_size(space)),
        scoring="roc_auc",
        cv=cv,
        random_state=random_state,
        n_jobs=1,
        refit=True,
    )
    search.fit(X, y)
    return search.best_estimator_, search.best_params_, search.best_score_


def _grid_size(space):
    size = 1
    for values in space.values():
        size *= len(values)
    return size


def out_of_fold_proba(model, X, y, cv=None):
    """
    Out-of-fold churn probabilities for every TRAINING row.
    Use these (not test data) to choose the decision threshold.
    """
    cv = cv or make_cv()
    return cross_val_predict(
        clone(model), X, y, cv=cv, method="predict_proba"
    )[:, 1]


# ----------------------------------------------------------------------
# Persistence
# ----------------------------------------------------------------------
def save_model(model, filepath, threshold=None, feature_names=None):
    """
    Save the fitted model with its decision threshold and the feature
    order it expects, so the file is self-describing.
    """
    joblib.dump(
        {
            "model": model,
            "threshold": threshold,
            "feature_names": list(feature_names)
            if feature_names is not None else None,
        },
        filepath,
    )


def load_model(filepath):
    """Returns the dict written by save_model()."""
    return joblib.load(filepath)