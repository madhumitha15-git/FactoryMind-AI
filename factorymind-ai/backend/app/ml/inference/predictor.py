from pathlib import Path
from typing import Any

import joblib

from app.core.config import settings
from app.core.exceptions import AppError
from app.ml.explainability.shap_explainer import ShapExplainerService
from app.ml.training.preprocess import single_reading_to_dataframe


class FailurePredictor:
    """Loads persisted failure prediction model and runs inference + SHAP explanations."""

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir or settings.ML_MODELS_DIR
        self._bundle: dict[str, Any] | None = None
        self._shap_service: ShapExplainerService | None = None

    def _artifact_path(self) -> Path:
        return self.models_dir / "failure_model.joblib"

    def is_ready(self) -> bool:
        return self._artifact_path().exists()

    def load(self, force_reload: bool = False) -> dict[str, Any]:
        if self._bundle is not None and not force_reload:
            return self._bundle
        path = self._artifact_path()
        if not path.exists():
            raise AppError(
                "Failure prediction model artifact not found. Run ML training first.",
                status_code=503,
                code="ml_model_not_trained",
            )
        self._bundle = joblib.load(path)
        self._shap_service = ShapExplainerService(
            self._bundle["model"],
            self._bundle.get("background_sample"),
        )
        return self._bundle

    def predict(self, reading: dict[str, Any]) -> dict[str, Any]:
        bundle = self.load()
        X_row = single_reading_to_dataframe(reading)
        model = bundle["model"]
        prob = float(model.predict_proba(X_row)[:, 1][0])
        predicted_failure = prob >= 0.5

        shap_dict, ranked_features, summary = (
            self._shap_service.explain_single(X_row)
            if self._shap_service
            else ({}, [], "")
        )
        return {
            "failure_probability": round(prob, 4),
            "predicted_failure": bool(predicted_failure),
            "algorithm": bundle.get("algorithm"),
            "version": bundle.get("version"),
            "shap_values": shap_dict,
            "top_features": ranked_features,
            "explanation_summary": summary,
            "engineered_features": X_row.iloc[0].to_dict(),
        }

    def get_global_importance(self) -> list[dict[str, Any]]:
        self.load()
        return self._shap_service.global_importance() if self._shap_service else []


failure_predictor = FailurePredictor()
