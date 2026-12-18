from pathlib import Path
from typing import Any

import joblib
import numpy as np

from app.core.config import settings
from app.core.exceptions import AppError
from app.ml.training.preprocess import RAW_SENSOR_COLUMNS


class AnomalyDetector:
    """Isolation Forest anomaly detection with normalized scores and per-sensor deviation analysis."""

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir or settings.ML_MODELS_DIR
        self._bundle: dict[str, Any] | None = None

    def _artifact_path(self) -> Path:
        return self.models_dir / "anomaly_model.joblib"

    def is_ready(self) -> bool:
        return self._artifact_path().exists()

    def load(self, force_reload: bool = False) -> dict[str, Any]:
        if self._bundle is not None and not force_reload:
            return self._bundle
        path = self._artifact_path()
        if not path.exists():
            raise AppError(
                "Anomaly detection model artifact not found. Run ML training first.",
                status_code=503,
                code="anomaly_model_not_trained",
            )
        self._bundle = joblib.load(path)
        return self._bundle

    def detect(self, reading: dict[str, Any]) -> dict[str, Any]:
        bundle = self.load()
        pipeline = bundle["pipeline"]
        calibration = bundle["score_calibration"]
        sensor_stats = bundle["sensor_stats"]

        vec = np.array(
            [[float(reading[col]) for col in RAW_SENSOR_COLUMNS]],
            dtype=float,
        )
        raw_pred = int(pipeline.predict(vec)[0])  # -1 = anomaly, 1 = normal
        raw_decision = float(pipeline.decision_function(vec)[0])

        # Lower decision_function => more anomalous. Map [p95 .. p05] -> [0.0 .. 1.0].
        p05 = float(calibration["p05"])
        p95 = float(calibration["p95"])
        span = max(1e-6, p95 - p05)
        normalized_score = float(np.clip((p95 - raw_decision) / span, 0.0, 1.0))

        is_anomaly = raw_pred == -1 or normalized_score >= 0.70

        unusual_sensors: list[dict[str, Any]] = []
        for idx, col in enumerate(RAW_SENSOR_COLUMNS):
            val = float(vec[0, idx])
            stats = sensor_stats[col]
            z_score = (val - stats["mean"]) / max(1e-6, stats["std"])
            if abs(z_score) >= 1.75 or val < stats["p05"] or val > stats["p95"]:
                direction = "high" if z_score >= 0 else "low"
                unusual_sensors.append(
                    {
                        "sensor": col,
                        "value": round(val, 3),
                        "baseline_mean": stats["mean"],
                        "p05": stats["p05"],
                        "p95": stats["p95"],
                        "z_score": round(float(z_score), 2),
                        "direction": direction,
                    }
                )
        unusual_sensors.sort(key=lambda item: abs(item["z_score"]), reverse=True)

        if normalized_score >= 0.85:
            severity = "critical"
        elif normalized_score >= settings.ANOMALY_HIGH_SEVERITY_SCORE:
            severity = "high"
        elif is_anomaly or normalized_score >= 0.45:
            severity = "medium"
        else:
            severity = "low"

        if unusual_sensors:
            sensor_desc = ", ".join(
                f"{s['sensor']}={s['value']} ({s['direction']}, z={s['z_score']:+.2f})"
                for s in unusual_sensors[:3]
            )
            explanation = (
                f"Anomaly score {normalized_score:.2f} ({severity}). Unusual sensor readings: {sensor_desc}. "
                "Note: An anomaly indicates statistical deviation from baseline, not a confirmed mechanical failure."
            )
        else:
            explanation = (
                f"Anomaly score {normalized_score:.2f} ({severity}). "
                "All individual sensors are within normal operating percentiles."
            )

        return {
            "anomaly_score": round(normalized_score, 4),
            "is_anomaly": bool(is_anomaly),
            "severity": severity,
            "unusual_sensors": unusual_sensors,
            "explanation": explanation,
            "version": bundle.get("version"),
        }


anomaly_detector = AnomalyDetector()
