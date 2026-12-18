import math

from app.agents.state.investigation_state import InvestigationState
from app.core.config import settings
from app.ml.inference.anomaly_detector import anomaly_detector
from app.ml.inference.health_assessor import MachineHealthAssessor
from app.ml.inference.predictor import failure_predictor
from app.websocket.manager import ws_manager


def ml_risk_analysis_node(state: InvestigationState) -> dict:
    """Node 3: Invoke real ML failure prediction model + SHAP explainability."""
    history = list(state.get("node_history") or [])
    history.append("ml_risk_analysis")
    latest = state.get("latest_reading")

    if not latest:
        return {
            "ml_output": {"available": False, "reason": "No sensor readings available."},
            "model_predictions": {"available": False},
            "risk_level": state.get("machine_context", {}).get("risk_level", "medium"),
            "node_history": history,
        }

    if not failure_predictor.is_ready():
        return {
            "ml_output": {
                "available": False,
                "reason": "ML failure model has not been trained yet.",
            },
            "model_predictions": {"available": False},
            "risk_level": state.get("machine_context", {}).get("risk_level", "medium"),
            "node_history": history,
        }

    pred = failure_predictor.predict(latest)
    prob = pred["failure_probability"]
    if prob >= settings.RISK_CRITICAL_PROB_THRESHOLD:
        risk_level = "critical"
    elif prob >= settings.RISK_HIGH_PROB_THRESHOLD:
        risk_level = "high"
    elif prob >= settings.RISK_MEDIUM_PROB_THRESHOLD:
        risk_level = "medium"
    else:
        risk_level = "low"

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "node": "ml_risk_analysis",
            "status": "running",
        },
    )

    return {
        "ml_output": {"available": True, **pred},
        "model_predictions": {
            "available": True,
            "failure_probability": pred["failure_probability"],
            "predicted_failure": pred["predicted_failure"],
            "algorithm": pred["algorithm"],
            "top_features": pred["top_features"][:5],
            "explanation_summary": pred["explanation_summary"],
        },
        "risk_level": risk_level,
        "node_history": history,
    }


def anomaly_analysis_node(state: InvestigationState) -> dict:
    """Node 4: Run Isolation Forest anomaly detection and evaluate physical domain envelope."""
    history = list(state.get("node_history") or [])
    history.append("anomaly_analysis")
    facts = list(state.get("observed_facts") or [])
    latest = state.get("latest_reading")

    if not latest:
        return {
            "anomaly_output": {"available": False, "reason": "No sensor readings available."},
            "node_history": history,
        }

    anom_result: dict = {"available": False}
    if anomaly_detector.is_ready():
        anom_result = {"available": True, **anomaly_detector.detect(latest)}
        facts.append(anom_result["explanation"])
    else:
        anom_result = {"available": False, "reason": "Anomaly detector model not trained."}

    # Physical operating checks grounded directly in sensor measurements
    temp_diff = latest["process_temperature_k"] - latest["air_temperature_k"]
    rpm = latest["rotational_speed_rpm"]
    torque = latest["torque_nm"]
    tool_wear = latest["tool_wear_min"]
    power_w = torque * (rpm * (2.0 * math.pi / 60.0))

    domain_flags: list[str] = []
    if temp_diff < 8.6 and rpm < 1380:
        domain_flags.append(f"Thermal differential {temp_diff:.2f} K (< 8.6 K) at {rpm:.0f} rpm (HDF signature)")
    if power_w < 3500 or power_w > 9000:
        domain_flags.append(f"Shaft power {power_w:.0f} W outside 3,500-9,000 W band (PWF signature)")
    if torque > 55.0 or (torque * tool_wear) > 11000:
        domain_flags.append(f"High mechanical strain: torque={torque:.1f} Nm, torque*wear={torque * tool_wear:.0f} (OSF signature)")
    if tool_wear >= settings.TOOL_WEAR_WARNING_MIN:
        domain_flags.append(f"Elevated tool wear: {tool_wear:.1f} min (TWF signature)")

    anom_result["domain_flags"] = domain_flags
    anom_result["computed_temp_diff_k"] = round(temp_diff, 2)
    anom_result["computed_power_w"] = round(power_w, 1)

    ml_prob = state.get("ml_output", {}).get("failure_probability", 0.0) or 0.0
    health = MachineHealthAssessor.assess(
        reading=latest,
        failure_probability=ml_prob,
        anomaly_score=anom_result.get("anomaly_score", 0.0) or 0.0,
        is_anomaly=bool(anom_result.get("is_anomaly", False)),
        recent_anomaly_count=len(state.get("previous_anomalies") or []),
        current_status=state.get("machine_context", {}).get("status", "operational"),
    )

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "node": "anomaly_analysis",
            "status": "running",
        },
    )

    return {
        "anomaly_output": anom_result,
        "risk_level": health["risk_level"],
        "observed_facts": facts,
        "node_history": history,
    }
