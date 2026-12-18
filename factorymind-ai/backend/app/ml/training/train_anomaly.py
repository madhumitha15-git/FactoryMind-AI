import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.core.config import settings
from app.ml.training.preprocess import (
    RAW_SENSOR_COLUMNS,
    TARGET_COLUMN,
    extract_anomaly_features,
    normalize_ai4i_dataframe,
)


def train_anomaly_model(
    dataset_path: Path,
    models_dir: Path | None = None,
    random_state: int = 42,
) -> dict[str, Any]:
    """Train an Isolation Forest anomaly detector on the 5 physical sensor features."""
    out_models_dir = models_dir or settings.ML_MODELS_DIR
    out_models_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(dataset_path)
    norm_df = normalize_ai4i_dataframe(raw_df)
    X_all = extract_anomaly_features(norm_df)

    # Fit primarily on non-failure baseline operating readings when label is present
    if TARGET_COLUMN in norm_df.columns:
        normal_mask = norm_df[TARGET_COLUMN].astype(int) == 0
        X_fit = X_all[normal_mask]
    else:
        X_fit = X_all

    pipeline = Pipeline(
        [
            ("scaler", StandardScaler()),
            (
                "iforest",
                IsolationForest(
                    n_estimators=200,
                    contamination=0.04,
                    random_state=random_state,
                    n_jobs=-1,
                ),
            ),
        ]
    )
    pipeline.fit(X_fit)

    # Compute calibration bounds for raw decision_function -> normalized [0, 1] score
    raw_scores = pipeline.decision_function(X_all)
    p05 = float(np.percentile(raw_scores, 5))
    p95 = float(np.percentile(raw_scores, 95))

    sensor_stats: dict[str, dict[str, float]] = {}
    for idx, col in enumerate(RAW_SENSOR_COLUMNS):
        col_vals = X_fit[:, idx]
        sensor_stats[col] = {
            "mean": round(float(np.mean(col_vals)), 4),
            "std": round(float(max(1e-6, np.std(col_vals))), 4),
            "p05": round(float(np.percentile(col_vals, 5)), 4),
            "p95": round(float(np.percentile(col_vals, 95)), 4),
        }

    version = datetime.now(UTC).strftime("v%Y%m%d.%H%M%S")
    artifact_path = out_models_dir / "anomaly_model.joblib"
    joblib.dump(
        {
            "pipeline": pipeline,
            "feature_columns": RAW_SENSOR_COLUMNS,
            "score_calibration": {"p05": p05, "p95": p95},
            "sensor_stats": sensor_stats,
            "version": version,
        },
        artifact_path,
    )

    preds = pipeline.predict(X_all)
    flagged_rate = float(np.mean(preds == -1))

    metadata = {
        "model_name": "ai4i_isolation_forest",
        "model_type": "anomaly_detection",
        "version": version,
        "algorithm": "isolation_forest",
        "artifact_path": str(artifact_path),
        "feature_columns": RAW_SENSOR_COLUMNS,
        "metrics": {
            "baseline_fit_samples": int(len(X_fit)),
            "total_evaluated_samples": int(len(X_all)),
            "anomaly_flag_rate": round(flagged_rate, 4),
            "contamination": 0.04,
        },
        "sensor_stats": sensor_stats,
        "trained_at": datetime.now(UTC).isoformat(),
    }
    (out_models_dir / "anomaly_model_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata
