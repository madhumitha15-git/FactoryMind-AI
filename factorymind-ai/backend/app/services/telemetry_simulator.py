import random
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.redis_client import redis_manager
from app.ml.inference.anomaly_detector import anomaly_detector
from app.ml.inference.health_assessor import MachineHealthAssessor
from app.ml.inference.predictor import failure_predictor
from app.models.machine import SensorReading
from app.models.prediction import AnomalyEvent, PredictionResult
from app.models.user import User
from app.services.machine_service import get_machine_or_404
from app.websocket.manager import ws_manager


def simulate_telemetry_step(
    db: Session,
    machine_id: int,
    user: User,
    mode: str = "normal",  # "normal" | "high_torque_drift" | "thermal_drift"
) -> dict[str, Any]:
    """
    Controlled telemetry simulator for real-time end-to-end demonstrations.
    Explicitly sets is_simulated=True, source='simulator', and never fabricates confirmed failures.
    """
    machine = get_machine_or_404(db, machine_id, user)
    latest = db.execute(
        select(SensorReading)
        .where(SensorReading.machine_id == machine.id)
        .order_by(SensorReading.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    base_air = latest.air_temperature_k if latest else 299.5
    base_proc = latest.process_temperature_k if latest else 309.5
    base_rpm = latest.rotational_speed_rpm if latest else 1500.0
    base_torque = latest.torque_nm if latest else 40.0
    base_wear = latest.tool_wear_min if latest else 85.0

    if mode == "high_torque_drift":
        air_t = round(base_air + random.uniform(-0.3, 0.4), 2)
        proc_t = round(base_proc + random.uniform(0.2, 0.8), 2)
        rpm = round(max(1150.0, min(1450.0, base_rpm - random.uniform(60.0, 140.0))), 1)
        torque = round(min(72.0, max(56.0, base_torque + random.uniform(8.0, 16.0))), 2)
        tool_wear = round(min(240.0, max(185.0, base_wear + random.uniform(5.0, 15.0))), 1)
    elif mode == "thermal_drift":
        air_t = round(min(306.0, base_air + random.uniform(1.5, 3.0)), 2)
        proc_t = round(air_t + random.uniform(6.8, 8.2), 2)  # < 8.6K differential
        rpm = round(random.uniform(1220.0, 1340.0), 1)
        torque = round(random.uniform(44.0, 52.0), 2)
        tool_wear = round(min(230.0, base_wear + 3.0), 1)
    else:
        air_t = round(298.5 + random.uniform(-0.8, 0.8), 2)
        proc_t = round(air_t + 10.2 + random.uniform(-0.4, 0.4), 2)
        rpm = round(1520.0 + random.uniform(-60.0, 60.0), 1)
        torque = round(38.0 + random.uniform(-4.0, 4.0), 2)
        tool_wear = round(min(140.0, base_wear + random.uniform(0.5, 2.0)), 1)

    now = datetime.now(UTC)
    reading = SensorReading(
        machine_id=machine.id,
        product_type=latest.product_type if latest else "M",
        air_temperature_k=air_t,
        process_temperature_k=proc_t,
        rotational_speed_rpm=rpm,
        torque_nm=torque,
        tool_wear_min=tool_wear,
        machine_failure=None,  # Simulator never fabricates confirmed failures
        is_simulated=True,
        source="simulator",
        simulated_timestamp=now,
        extra_metadata={"simulation_mode": mode},
    )
    db.add(reading)
    db.flush()

    vec = {
        "product_type": reading.product_type or "M",
        "air_temperature_k": air_t,
        "process_temperature_k": proc_t,
        "rotational_speed_rpm": rpm,
        "torque_nm": torque,
        "tool_wear_min": tool_wear,
    }

    fail_prob = machine.latest_failure_probability or 0.05
    pred_id = None
    if failure_predictor.is_ready():
        pred = failure_predictor.predict(vec)
        fail_prob = pred["failure_probability"]
        pr = PredictionResult(
            machine_id=machine.id,
            sensor_reading_id=reading.id,
            failure_probability=fail_prob,
            predicted_failure=pred["predicted_failure"],
            risk_level="high" if fail_prob >= 0.55 else "low",
            health_score=machine.health_score,
            shap_values=pred["shap_values"],
            top_features=pred["top_features"],
            explanation_summary=pred["explanation_summary"],
            is_simulated=True,
        )
        db.add(pr)
        db.flush()
        pred_id = pr.id

    anom_score = 0.1
    is_anom = False
    anom_event = None
    if anomaly_detector.is_ready():
        anom = anomaly_detector.detect(vec)
        anom_score = anom["anomaly_score"]
        is_anom = anom["is_anomaly"]
        anom_event = AnomalyEvent(
            machine_id=machine.id,
            sensor_reading_id=reading.id,
            anomaly_score=anom_score,
            is_anomaly=is_anom,
            severity=anom["severity"],
            unusual_sensors=anom["unusual_sensors"],
            explanation=anom["explanation"],
            is_simulated=True,
        )
        db.add(anom_event)
        db.flush()

    health = MachineHealthAssessor.assess(
        reading=vec,
        failure_probability=fail_prob,
        anomaly_score=anom_score,
        is_anomaly=is_anom,
        current_status=machine.status,
    )
    machine.health_score = health["health_score"]
    machine.risk_level = health["risk_level"]
    machine.status = health["derived_status"]
    machine.latest_failure_probability = fail_prob
    machine.latest_anomaly_score = anom_score
    db.commit()
    redis_manager.cache_delete_prefix("dashboard:")

    ws_manager.broadcast_sync(
        "machine_status_updated",
        {
            "machine_id": machine.id,
            "machine_code": machine.machine_code,
            "status": machine.status,
            "risk_level": machine.risk_level,
            "health_score": machine.health_score,
            "failure_probability": fail_prob,
            "anomaly_score": anom_score,
            "is_simulated": True,
        },
    )
    if is_anom and anom_event:
        ws_manager.broadcast_sync(
            "anomaly_detected",
            {
                "machine_id": machine.id,
                "machine_code": machine.machine_code,
                "anomaly_id": anom_event.id,
                "severity": anom_event.severity,
                "anomaly_score": anom_score,
                "is_simulated": True,
            },
        )
    ws_manager.broadcast_sync("dashboard_refresh", {"reason": "simulated_telemetry", "machine_id": machine.id})

    return {
        "reading_id": reading.id,
        "prediction_id": pred_id,
        "anomaly_id": anom_event.id if anom_event else None,
        "machine_id": machine.id,
        "status": machine.status,
        "risk_level": machine.risk_level,
        "health_score": machine.health_score,
        "failure_probability": fail_prob,
        "anomaly_score": anom_score,
        "is_anomaly": is_anom,
        "is_simulated": True,
        "simulation_mode": mode,
        "simulated_timestamp": now.isoformat(),
    }
