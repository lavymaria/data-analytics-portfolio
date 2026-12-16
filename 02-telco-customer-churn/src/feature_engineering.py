# src/feature_engineering.py

"""
Feature Engineering Module
--------------------------
Reusable feature engineering functions for the
Telco Customer Churn project.
"""


import numpy as np
import pandas as pd

SERVICE_COLUMNS = [
    "onlinesecurity", "onlinebackup", "deviceprotection",
    "techsupport", "streamingtv", "streamingmovies",
]

TENURE_BINS = [-0.001, 12, 24, 48, 72]
TENURE_LABELS = ["new", "developing", "established", "loyal"]
CHARGE_LABELS = ["low", "medium", "high", "premium"]


class FeatureEngineer:
    """fit() on TRAIN data, then transform() train and test alike."""

    def __init__(self, tenure_bins=None, tenure_labels=None,
                 charge_labels=None):
        self.tenure_bins = tenure_bins or TENURE_BINS
        self.tenure_labels = tenure_labels or TENURE_LABELS
        self.charge_labels = charge_labels or CHARGE_LABELS
        self.charge_edges_ = None

    # -- learn ---------------------------------------------------------
    def fit(self, df):
        qs = np.linspace(0, 1, len(self.charge_labels) + 1)
        edges = df["monthlycharges"].quantile(qs).to_numpy().copy()
        edges[0], edges[-1] = -np.inf, np.inf
        self.charge_edges_ = edges
        return self

    # -- apply ---------------------------------------------------------
    def create_tenure_group(self, df):
        df = df.copy()
        df["tenure_group"] = pd.cut(
            df["tenure"],
            bins=self.tenure_bins,
            labels=self.tenure_labels,
        )
        return df

    def create_charge_band(self, df):
        if self.charge_edges_ is None:
            raise RuntimeError("Call fit() on training data first.")
        df = df.copy()
        df["charge_band"] = pd.cut(
            df["monthlycharges"],
            bins=self.charge_edges_,
            labels=self.charge_labels,
        )
        return df

    def create_service_count(self, df):
        df = df.copy()
        df["num_additional_services"] = (
            df[SERVICE_COLUMNS].eq("Yes").sum(axis=1)
        )
        return df

    def transform(self, df):
        df = self.create_tenure_group(df)
        df = self.create_charge_band(df)
        df = self.create_service_count(df)
        return df

    def fit_transform(self, df):
        return self.fit(df).transform(df)

    # -- encode ----------------------------------------------------------
    @staticmethod
    def encode_features(df, columns=None):
        """One-hot encode; pass the TRAIN column list to align test data."""
        encoded = pd.get_dummies(df, drop_first=True)
        if columns is not None:
            encoded = encoded.reindex(columns=columns, fill_value=0)
        return encoded


# ----------------------------------------------------------------------
# Redundancy removal (works on the already-encoded model table)
# ----------------------------------------------------------------------
REDUNDANT_NUMERIC = ["totalcharges", "charge_per_month_tenure"]


def drop_redundant_features(df, drop_binned=True):
    """
    Remove columns that carry no new information and wreck the
    interpretation of linear-model coefficients:

    * totalcharges, charge_per_month_tenure  (~ tenure x monthlycharges,
      VIF > 10)
    * '<service>_No internet service' dummies: identical to
      internetservice_No
    * multiplelines_No phone service: the exact complement of
      phoneservice_Yes
    * (drop_binned=True) tenure_group_* and charge_band_* dummies: bins of
      tenure / monthlycharges, which are already in the table.
    """
    df = df.copy()
    to_drop = [c for c in REDUNDANT_NUMERIC if c in df.columns]
    to_drop += [
        c for c in df.columns
        if c.endswith("_No internet service")
    ]
    to_drop += [
        c for c in ["multiplelines_No phone service"] if c in df.columns
    ]
    if drop_binned:
        to_drop += [
            c for c in df.columns
            if c.startswith(("tenure_group_", "charge_band_"))
        ]
    return df.drop(columns=to_drop)
