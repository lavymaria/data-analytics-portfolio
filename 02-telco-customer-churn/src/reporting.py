

# src/reporting.py
"""Business insights and executive reporting."""

import numpy as np
import pandas as pd


class BusinessReportGenerator:

    @staticmethod
    def create_model_summary(comparison_df, sort_by="ROC-AUC"):
        """Best model row by the chosen metric."""
        return comparison_df.sort_values(sort_by, ascending=False).iloc[0]

    @staticmethod
    def create_logistic_feature_importance(model, feature_names):
        """
        Signed coefficients and odds ratios for a Pipeline(scaler, LR)
        or a bare LogisticRegression.

        Because features are standardised, each coefficient is the change
        in log-odds for a ONE-STANDARD-DEVIATION increase in the feature
        (for a 0/1 dummy that is a small slice of the 0->1 jump). Read
        odds ratios as "odds multiplied by X per 1 SD", not "X times more
        likely".
        """
        lr = model.named_steps["model"] if hasattr(model, "named_steps") \
            else model

        out = pd.DataFrame({
            "Feature": list(feature_names),
            "Coefficient": lr.coef_[0],
        })
        out["Odds_Ratio_per_SD"] = np.exp(out["Coefficient"])
        out["Abs_Coefficient"] = out["Coefficient"].abs()
        return out.sort_values("Abs_Coefficient", ascending=False)

    @staticmethod
    def create_risk_profile(df, group_column, target_column="churn"):
        return (
            df.groupby(group_column, observed=True)[target_column]
            .agg(churn_rate="mean", customers="size")
            .sort_values("churn_rate", ascending=False)
            .reset_index()
        )

    @staticmethod
    def calculate_business_impact(
        y_true, y_proba, threshold,
        offer_cost, customer_value, success_rate,
    ):
        """
        Impact computed from REAL model output on held-out data.
        offer_cost / customer_value / success_rate are assumptions you
        must replace with company figures.
        """
        y_true = np.asarray(y_true).astype(int)
        flagged = np.asarray(y_proba) >= threshold
        tp = int((flagged & (y_true == 1)).sum())
        n_flagged = int(flagged.sum())

        revenue_saved = tp * success_rate * customer_value
        campaign_cost = n_flagged * offer_cost

        return {
            "Threshold": threshold,
            "Customers flagged": n_flagged,
            "Churners reached": tp,
            "Churners missed": int(y_true.sum()) - tp,
            "Expected customers saved": round(tp * success_rate, 1),
            "Expected revenue saved": round(revenue_saved, 2),
            "Campaign cost": round(campaign_cost, 2),
            "Expected net benefit": round(revenue_saved - campaign_cost, 2),
        }

    @staticmethod
    def export_report(sheets: dict, file_path):
        with pd.ExcelWriter(file_path) as writer:
            for name, frame in sheets.items():
                frame.to_excel(writer, sheet_name=str(name)[:31],
                               index=False)
