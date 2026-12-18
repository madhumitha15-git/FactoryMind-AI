from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.pipeline import Pipeline

from app.ml.training.preprocess import FEATURE_COLUMNS


class ShapExplainerService:
    """Computes global and per-prediction SHAP feature contributions."""

    def __init__(self, model: Any, background_sample: pd.DataFrame | None = None) -> None:
        self.model = model
        self.background = (
            background_sample[FEATURE_COLUMNS]
            if background_sample is not None and not background_sample.empty
            else None
        )
        self._explainer = self._build_explainer()

    def _build_explainer(self) -> Any:
        target = self.model
        if isinstance(target, Pipeline):
            # Linear model wrapped in StandardScaler pipeline
            if self.background is not None:
                transformed_bg = target[:-1].transform(self.background)
                return shap.LinearExplainer(target[-1], transformed_bg)
            return None
        try:
            return shap.TreeExplainer(target)
        except Exception:
            if self.background is not None:
                return shap.KernelExplainer(
                    lambda x: target.predict_proba(pd.DataFrame(x, columns=FEATURE_COLUMNS))[:, 1],
                    self.background.iloc[:50],
                )
            return None

    def explain_single(self, X_row: pd.DataFrame) -> tuple[dict[str, float], list[dict[str, Any]], str]:
        """Return (shap_values_dict, top_features_list, human_readable_summary)."""
        row = X_row[FEATURE_COLUMNS]
        vals = np.zeros(len(FEATURE_COLUMNS), dtype=float)

        if self._explainer is not None:
            try:
                if isinstance(self.model, Pipeline):
                    transformed = self.model[:-1].transform(row)
                    raw_shap = self._explainer.shap_values(transformed)
                else:
                    raw_shap = self._explainer.shap_values(row)

                if isinstance(raw_shap, list):
                    # Binary classifier returning [class_0, class_1]
                    arr = np.asarray(raw_shap[-1])
                else:
                    arr = np.asarray(raw_shap)
                    if arr.ndim == 3:
                        # Shape (n_samples, n_features, 2)
                        arr = arr[:, :, 1]
                vals = np.asarray(arr[0], dtype=float).ravel()
            except Exception:
                vals = np.zeros(len(FEATURE_COLUMNS), dtype=float)

        shap_dict = {
            col: round(float(vals[idx]), 5) for idx, col in enumerate(FEATURE_COLUMNS)
        }
        row_values = row.iloc[0].to_dict()
        ranked = sorted(
            [
                {
                    "feature": col,
                    "value": round(float(row_values[col]), 3),
                    "shap_value": round(float(shap_dict[col]), 5),
                    "abs_impact": round(abs(float(shap_dict[col])), 5),
                    "direction": "increases_risk" if shap_dict[col] >= 0 else "decreases_risk",
                }
                for col in FEATURE_COLUMNS
            ],
            key=lambda item: item["abs_impact"],
            reverse=True,
        )
        top_3 = ranked[:3]
        drivers = ", ".join(
            f"{item['feature']}={item['value']} ({'+' if item['shap_value'] >= 0 else ''}{item['shap_value']:.3f})"
            for item in top_3
        )
        summary = f"Top SHAP drivers: {drivers}."
        return shap_dict, ranked, summary

    def global_importance(self) -> list[dict[str, Any]]:
        """Compute global mean |SHAP| feature importance over the training background sample."""
        if self._explainer is None or self.background is None:
            return [{"feature": col, "mean_abs_shap": 0.0} for col in FEATURE_COLUMNS]

        sample = self.background.iloc[:100]
        try:
            if isinstance(self.model, Pipeline):
                raw_shap = self._explainer.shap_values(self.model[:-1].transform(sample))
            else:
                raw_shap = self._explainer.shap_values(sample)

            if isinstance(raw_shap, list):
                arr = np.asarray(raw_shap[-1])
            else:
                arr = np.asarray(raw_shap)
                if arr.ndim == 3:
                    arr = arr[:, :, 1]
            mean_abs = np.mean(np.abs(arr), axis=0)
            return sorted(
                [
                    {"feature": col, "mean_abs_shap": round(float(mean_abs[i]), 5)}
                    for i, col in enumerate(FEATURE_COLUMNS)
                ],
                key=lambda x: x["mean_abs_shap"],
                reverse=True,
            )
        except Exception:
            return [{"feature": col, "mean_abs_shap": 0.0} for col in FEATURE_COLUMNS]
