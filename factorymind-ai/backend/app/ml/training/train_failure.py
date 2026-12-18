import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from app.core.config import settings
from app.ml.evaluation.metrics import compute_classification_metrics
from app.ml.training.preprocess import (
    FEATURE_COLUMNS,
    TARGET_COLUMN,
    engineer_features,
    normalize_ai4i_dataframe,
)


def train_failure_models(
    dataset_path: Path,
    models_dir: Path | None = None,
    reports_dir: Path | None = None,
    random_state: int = 42,
) -> dict[str, Any]:
    """
    Train and evaluate Logistic Regression, Random Forest, XGBoost, and XGBoost+SMOTE
    using a stratified train-test split with zero target leakage.
    """
    out_models_dir = models_dir or settings.ML_MODELS_DIR
    out_reports_dir = reports_dir or (out_models_dir.parent / "reports")
    out_models_dir.mkdir(parents=True, exist_ok=True)
    out_reports_dir.mkdir(parents=True, exist_ok=True)

    raw_df = pd.read_csv(dataset_path)
    norm_df = normalize_ai4i_dataframe(raw_df)
    X = engineer_features(norm_df)
    y = norm_df[TARGET_COLUMN].astype(int).to_numpy()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=random_state, stratify=y
    )

    neg_count = int(np.sum(y_train == 0))
    pos_count = max(1, int(np.sum(y_train == 1)))
    scale_pos_weight = float(neg_count / pos_count)

    candidates: dict[str, Any] = {
        "logistic_regression": Pipeline(
            [
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        class_weight="balanced",
                        max_iter=1000,
                        random_state=random_state,
                    ),
                ),
            ]
        ),
        "random_forest": RandomForestClassifier(
            n_estimators=250,
            max_depth=12,
            min_samples_leaf=2,
            class_weight="balanced",
            random_state=random_state,
            n_jobs=-1,
        ),
        "xgboost": XGBClassifier(
            n_estimators=250,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            scale_pos_weight=scale_pos_weight,
            eval_metric="aucpr",
            random_state=random_state,
            n_jobs=-1,
        ),
    }

    evaluation_results: dict[str, dict[str, Any]] = {}
    fitted_models: dict[str, Any] = {}

    for name, model in candidates.items():
        model.fit(X_train, y_train)
        y_prob = model.predict_proba(X_test)[:, 1]
        y_pred = (y_prob >= 0.5).astype(int)
        evaluation_results[name] = compute_classification_metrics(y_test, y_pred, y_prob)
        fitted_models[name] = model

    # Evaluate SMOTE strictly on training split only
    smote = SMOTE(random_state=random_state)
    X_train_smote, y_train_smote = smote.fit_resample(X_train, y_train)
    xgb_smote = XGBClassifier(
        n_estimators=250,
        max_depth=5,
        learning_rate=0.06,
        subsample=0.85,
        colsample_bytree=0.85,
        eval_metric="aucpr",
        random_state=random_state,
        n_jobs=-1,
    )
    xgb_smote.fit(X_train_smote, y_train_smote)
    y_prob_smote = xgb_smote.predict_proba(X_test)[:, 1]
    y_pred_smote = (y_prob_smote >= 0.5).astype(int)
    evaluation_results["xgboost_smote"] = compute_classification_metrics(
        y_test, y_pred_smote, y_prob_smote
    )
    fitted_models["xgboost_smote"] = xgb_smote

    # Select best model prioritizing PR-AUC and failure Recall + Precision balance
    def selection_score(metrics: dict[str, Any]) -> float:
        return 0.45 * metrics["pr_auc"] + 0.35 * metrics["recall"] + 0.20 * metrics["precision"]

    best_name = max(evaluation_results.keys(), key=lambda k: selection_score(evaluation_results[k]))
    best_model = fitted_models[best_name]
    best_metrics = evaluation_results[best_name]

    # Compute global SHAP / feature importance on a deterministic test sample
    background_sample = X_train.sample(n=min(200, len(X_train)), random_state=random_state)

    version = datetime.now(UTC).strftime("v%Y%m%d.%H%M%S")
    artifact_path = out_models_dir / "failure_model.joblib"
    joblib.dump(
        {
            "model": best_model,
            "algorithm": best_name,
            "feature_columns": FEATURE_COLUMNS,
            "background_sample": background_sample,
            "version": version,
        },
        artifact_path,
    )

    metadata = {
        "model_name": "ai4i_failure_predictor",
        "model_type": "failure_prediction",
        "version": version,
        "selected_algorithm": best_name,
        "artifact_path": str(artifact_path),
        "feature_columns": FEATURE_COLUMNS,
        "selected_metrics": best_metrics,
        "all_evaluated_models": evaluation_results,
        "dataset_info": {
            "path": str(dataset_path),
            "total_rows": int(len(raw_df)),
            "train_rows": int(len(X_train)),
            "test_rows": int(len(X_test)),
            "failure_rate": round(float(np.mean(y)), 4),
            "smote_applied_only_to_train": True,
        },
        "trained_at": datetime.now(UTC).isoformat(),
    }

    (out_models_dir / "failure_model_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    (out_reports_dir / "failure_evaluation_report.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata
