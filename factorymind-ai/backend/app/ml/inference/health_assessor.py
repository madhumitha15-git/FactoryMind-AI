import math
from typing import Any

from app.core.config import settings


class MachineHealthAssessor:
    """
    Documented deterministic health assessment combining:
    1. Failure probability from ML classifier (50% weight)
    2. Isolation Forest anomaly score (20% weight)
    3. Tool wear progression relative to critical threshold (15% weight)
    4. Physical operating envelope violations (temp diff, shaft power) (10% weight)
    5. Recent machine anomaly/failure history penalty (5% weight)
    """

    @staticmethod
    def assess(
        reading: dict[str, Any],
        failure_probability: float,
        anomaly_score: float,
        is_anomaly: bool,
        recent_anomaly_count: int = 0,
        current_status: str = "operational",
    ) -> dict[str, Any]:
        air_t = float(reading["air_temperature_k"])
        proc_t = float(reading["process_temperature_k"])
        rpm = float(reading["rotational_speed_rpm"])
        torque = float(reading["torque_nm"])
        tool_wear = float(reading["tool_wear_min"])

        temp_diff = proc_t - air_t
        power_w = torque * (rpm * (2.0 * math.pi / 60.0))

        evidence: list[str] = []

        # 1. Failure risk penalty (0 - 50)
        failure_penalty = 50.0 * min(max(failure_probability, 0.0), 1.0)
        evidence.append(
            f"Predicted failure probability is {failure_probability * 100:.1f}% "
            "(model estimate, distinct from confirmed failure)."
        )

        # 2. Anomaly score penalty (0 - 20)
        anomaly_penalty = 20.0 * min(max(anomaly_score, 0.0), 1.0)
        if is_anomaly:
            evidence.append(f"Isolation Forest flagged anomalous telemetry (score {anomaly_score:.2f}).")

        # 3. Tool wear penalty (0 - 15)
        wear_ratio = min(tool_wear / max(1.0, settings.TOOL_WEAR_CRITICAL_MIN), 1.2)
        wear_penalty = min(15.0, 15.0 * (wear_ratio / 1.2))
        if tool_wear >= settings.TOOL_WEAR_CRITICAL_MIN:
            evidence.append(
                f"Tool wear ({tool_wear:.1f} min) exceeds critical replacement threshold "
                f"({settings.TOOL_WEAR_CRITICAL_MIN:.0f} min)."
            )
        elif tool_wear >= settings.TOOL_WEAR_WARNING_MIN:
            evidence.append(
                f"Tool wear ({tool_wear:.1f} min) entered warning band "
                f"(>= {settings.TOOL_WEAR_WARNING_MIN:.0f} min)."
            )

        # 4. Operating envelope penalty (0 - 10)
        envelope_penalty = 0.0
        if temp_diff < 8.6 and rpm < 1380:
            envelope_penalty += 5.0
            evidence.append(
                f"Low thermal differential ({temp_diff:.2f} K < 8.6 K) at low speed ({rpm:.0f} rpm) increases HDF risk."
            )
        if power_w < 3500 or power_w > 9000:
            envelope_penalty += 5.0
            evidence.append(
                f"Shaft power ({power_w:.0f} W) is outside nominal 3,500–9,000 W operating envelope."
            )
        if torque > 55.0:
            envelope_penalty = min(10.0, envelope_penalty + 3.0)
            evidence.append(f"Elevated torque load ({torque:.1f} Nm > 55 Nm).")

        # 5. Recent history penalty (0 - 5)
        history_penalty = min(5.0, float(recent_anomaly_count) * 1.0)
        if recent_anomaly_count > 0:
            evidence.append(f"{recent_anomaly_count} recent anomaly event(s) recorded on this asset.")

        health_score = round(
            max(0.0, min(100.0, 100.0 - failure_penalty - anomaly_penalty - wear_penalty - envelope_penalty - history_penalty)),
            2,
        )

        # Risk classification via configurable thresholds
        if failure_probability >= settings.RISK_CRITICAL_PROB_THRESHOLD or health_score < 35.0:
            risk_level = "critical"
            recommended_action = (
                "Immediate inspection required: initiate LangGraph root-cause investigation and schedule "
                "controlled stop before continuing production."
            )
        elif failure_probability >= settings.RISK_HIGH_PROB_THRESHOLD or health_score < 60.0:
            risk_level = "high"
            recommended_action = (
                "High operational risk: trigger AI root-cause investigation and prepare preventive maintenance plan."
            )
        elif (
            failure_probability >= settings.RISK_MEDIUM_PROB_THRESHOLD
            or is_anomaly
            or tool_wear >= settings.TOOL_WEAR_WARNING_MIN
            or health_score < 80.0
        ):
            risk_level = "medium"
            recommended_action = (
                "Monitor closely and schedule targeted inspection at the next planned shift changeover."
            )
        else:
            risk_level = "low"
            recommended_action = "Continue standard automated monitoring; operating parameters nominal."

        # Derive machine operational status unless explicitly under_maintenance or offline
        if current_status in {"under_maintenance", "offline"}:
            derived_status = current_status
        elif risk_level == "critical":
            derived_status = "critical"
        elif risk_level in {"high", "medium"}:
            derived_status = "warning"
        else:
            derived_status = "operational"

        return {
            "health_score": health_score,
            "risk_level": risk_level,
            "derived_status": derived_status,
            "supporting_evidence": evidence,
            "recommended_next_action": recommended_action,
            "thresholds_applied": {
                "risk_medium_prob": settings.RISK_MEDIUM_PROB_THRESHOLD,
                "risk_high_prob": settings.RISK_HIGH_PROB_THRESHOLD,
                "risk_critical_prob": settings.RISK_CRITICAL_PROB_THRESHOLD,
                "tool_wear_warning_min": settings.TOOL_WEAR_WARNING_MIN,
                "tool_wear_critical_min": settings.TOOL_WEAR_CRITICAL_MIN,
                "anomaly_high_severity_score": settings.ANOMALY_HIGH_SEVERITY_SCORE,
            },
        }
