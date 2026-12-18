"""Train and evaluate Failure Prediction & Anomaly Detection ML pipelines on AI4I 2020."""

import json
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.ml.training.train_anomaly import train_anomaly_model
from app.ml.training.train_failure import train_failure_models


def main() -> None:
    dataset_path = PROJECT_ROOT / "ml" / "datasets" / "ai4i2020.csv"
    if not dataset_path.exists():
        raise FileNotFoundError(
            f"AI4I dataset not found at {dataset_path}. Run scripts/download_dataset.py first."
        )

    models_dir = PROJECT_ROOT / "ml" / "models"
    reports_dir = PROJECT_ROOT / "ml" / "reports"

    print("Training failure prediction models (LogReg, Random Forest, XGBoost, XGBoost+SMOTE)...")
    failure_meta = train_failure_models(dataset_path, models_dir=models_dir, reports_dir=reports_dir)
    print("Failure Prediction Evaluation:")
    print(json.dumps(failure_meta["all_evaluated_models"], indent=2))
    print(f"Selected best model: {failure_meta['selected_algorithm']} ({failure_meta['version']})")

    print("\nTraining Isolation Forest anomaly detector...")
    anomaly_meta = train_anomaly_model(dataset_path, models_dir=models_dir)
    print("Anomaly Detection Summary:")
    print(json.dumps(anomaly_meta["metrics"], indent=2))


if __name__ == "__main__":
    main()
