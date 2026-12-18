from pathlib import Path

import pandas as pd

from app.ml.inference.anomaly_detector import anomaly_detector
from app.ml.inference.predictor import failure_predictor
from app.ml.training.preprocess import FEATURE_COLUMNS, engineer_features
from tests.test_auth_factories_machines import register_and_login


def test_ml_schema_no_leakage_and_reproducibility():
    project_root = Path(__file__).resolve().parents[2]
    csv_path = project_root / "ml" / "datasets" / "ai4i2020.csv"
    df = pd.read_csv(csv_path).head(25)

    features = engineer_features(df)
    assert list(features.columns) == FEATURE_COLUMNS
    # Ensure zero target leakage columns in engineered features
    for forbidden in ("Machine failure", "machine_failure", "TWF", "HDF", "PWF", "OSF", "RNF", "UDI"):
        assert forbidden not in features.columns

    # Reproducibility & valid prediction probability bounds
    sample = {
        "product_type": "M",
        "air_temperature_k": 300.5,
        "process_temperature_k": 309.2,
        "rotational_speed_rpm": 1290.0,
        "torque_nm": 64.0,
        "tool_wear_min": 215.0,
    }
    p1 = failure_predictor.predict(sample)
    p2 = failure_predictor.predict(sample)
    assert 0.0 <= p1["failure_probability"] <= 1.0
    assert p1["failure_probability"] == p2["failure_probability"]
    assert len(p1["top_features"]) == len(FEATURE_COLUMNS)

    a1 = anomaly_detector.detect(sample)
    assert 0.0 <= a1["anomaly_score"] <= 1.0
    assert isinstance(a1["is_anomaly"], bool)
    assert "not a confirmed mechanical failure" in a1["explanation"].lower()


def test_csv_validation_ingestion_predictions_and_health(client):
    headers, _ = register_and_login(client, "mleng@factorymind.ai")
    f = client.post(
        "/api/v1/factories",
        json={"name": "Austin Fab", "code": "AUS-01"},
        headers=headers,
    ).json()
    m = client.post(
        "/api/v1/machines",
        json={"machine_code": "M-202", "name": "Lathe Beta", "factory_id": f["id"], "machine_type": "L"},
        headers=headers,
    ).json()

    # Upload CSV with valid rows, duplicate row, and invalid row
    csv_content = (
        b"UDI,Product ID,Type,Air temperature [K],Process temperature [K],Rotational speed [rpm],Torque [Nm],Tool wear [min],Machine failure,TWF,HDF,PWF,OSF,RNF\n"
        b"1,L47181,L,298.1,308.6,1551,42.8,0,0,0,0,0,0,0\n"
        b"1,L47181,L,298.1,308.6,1551,42.8,0,0,0,0,0,0,0\n"
        b"2,L47182,M,302.4,309.5,1210,66.5,220,1,0,0,0,1,0\n"
        b"3,L47183,Z,298.0,308.0,1500,40.0,10,0,0,0,0,0,0\n"
    )

    up = client.post(
        "/api/v1/ingestion/upload",
        data={"factory_id": str(f["id"]), "machine_id": str(m["id"])},
        files={"file": ("sample_ai4i.csv", csv_content, "text/csv")},
        headers=headers,
    )
    assert up.status_code == 201, up.text
    job = up.json()["job"]
    assert job["total_rows"] == 4
    assert job["imported_rows"] == 2
    assert job["duplicate_rows"] == 1
    assert job["invalid_rows"] == 1

    # Verify history preserves NULL simulated_timestamp & is_simulated=False for AI4I rows
    hist = client.get(f"/api/v1/machines/{m['id']}/history", headers=headers)
    assert hist.status_code == 200
    readings = hist.json()["sensor_readings"]
    assert len(readings) == 2
    assert readings[0]["is_simulated"] is False
    assert readings[0]["simulated_timestamp"] is None

    # Run ML failure prediction & anomaly detection
    pred = client.post(
        "/api/v1/predictions/failure",
        json={"machine_id": m["id"]},
        headers=headers,
    )
    assert pred.status_code == 200, pred.text
    assert 0.0 <= pred.json()["failure_probability"] <= 1.0
    assert len(pred.json()["top_features"]) > 0

    anom = client.post(
        "/api/v1/predictions/anomaly",
        json={"machine_id": m["id"]},
        headers=headers,
    )
    assert anom.status_code == 200, anom.text
    assert 0.0 <= anom.json()["anomaly_score"] <= 1.0

    # Machine health assessment reflects real ML outputs
    health = client.get(f"/api/v1/machines/{m['id']}/health", headers=headers)
    assert health.status_code == 200
    assert 0.0 <= health.json()["health_score"] <= 100.0
    assert health.json()["risk_level"] in {"low", "medium", "high", "critical"}
    assert len(health.json()["supporting_evidence"]) >= 1
