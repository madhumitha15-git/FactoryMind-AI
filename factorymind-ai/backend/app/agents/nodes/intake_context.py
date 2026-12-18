from sqlalchemy import select

from app.agents.state.investigation_state import InvestigationState
from app.db import session as db_session
from app.models.machine import Machine, SensorReading
from app.models.maintenance import MaintenanceRecord
from app.models.prediction import AnomalyEvent, PredictionResult
from app.websocket.manager import ws_manager


def investigation_intake_node(state: InvestigationState) -> dict:
    """Node 1: Initialize investigation workflow state and broadcast progress."""
    history = list(state.get("node_history") or [])
    history.append("investigation_intake")

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": state.get("machine_id"),
            "node": "investigation_intake",
            "status": "running",
        },
    )

    facts = [
        f"Investigation initiated for machine ID {state.get('machine_id')} (Factory {state.get('factory_id')}).",
        f"Trigger reason: {state.get('trigger_reason')}.",
    ]
    if state.get("user_notes"):
        facts.append(f"Engineer notes: {state['user_notes']}")

    return {
        "status": "running",
        "observed_facts": facts,
        "node_history": history,
        "retry_count": 0,
    }


def machine_context_retrieval_node(state: InvestigationState) -> dict:
    """Node 2: Retrieve machine metadata, sensor readings, anomalies, predictions, and maintenance logs."""
    history = list(state.get("node_history") or [])
    history.append("machine_context_retrieval")
    facts = list(state.get("observed_facts") or [])

    machine_id = int(state["machine_id"])
    with db_session.SessionLocal() as db:
        machine = db.execute(select(Machine).where(Machine.id == machine_id)).scalar_one_or_none()
        if not machine:
            return {
                "status": "failed",
                "error_message": f"Machine {machine_id} not found.",
                "node_history": history,
            }

        readings = (
            db.execute(
                select(SensorReading)
                .where(SensorReading.machine_id == machine_id)
                .order_by(SensorReading.id.desc())
                .limit(10)
            )
            .scalars()
            .all()
        )
        anomalies = (
            db.execute(
                select(AnomalyEvent)
                .where(AnomalyEvent.machine_id == machine_id)
                .order_by(AnomalyEvent.detected_at.desc())
                .limit(5)
            )
            .scalars()
            .all()
        )
        predictions = (
            db.execute(
                select(PredictionResult)
                .where(PredictionResult.machine_id == machine_id)
                .order_by(PredictionResult.created_at.desc())
                .limit(5)
            )
            .scalars()
            .all()
        )
        maintenance = (
            db.execute(
                select(MaintenanceRecord)
                .where(MaintenanceRecord.machine_id == machine_id)
                .order_by(MaintenanceRecord.performed_at.desc())
                .limit(5)
            )
            .scalars()
            .all()
        )

        machine_ctx = {
            "id": machine.id,
            "machine_code": machine.machine_code,
            "name": machine.name,
            "machine_type": machine.machine_type,
            "status": machine.status,
            "health_score": machine.health_score,
            "risk_level": machine.risk_level,
        }

        latest_reading = None
        if readings:
            r = readings[0]
            latest_reading = {
                "id": r.id,
                "product_type": r.product_type or "M",
                "air_temperature_k": r.air_temperature_k,
                "process_temperature_k": r.process_temperature_k,
                "rotational_speed_rpm": r.rotational_speed_rpm,
                "torque_nm": r.torque_nm,
                "tool_wear_min": r.tool_wear_min,
                "machine_failure": r.machine_failure,
                "twf": r.twf,
                "hdf": r.hdf,
                "pwf": r.pwf,
                "osf": r.osf,
                "rnf": r.rnf,
                "is_simulated": r.is_simulated,
                "source": r.source,
            }
            sim_tag = " [SIMULATED]" if r.is_simulated else " [CSV/HISTORICAL]"
            facts.append(
                f"Latest telemetry{sim_tag}: Air={r.air_temperature_k:.1f}K, "
                f"Process={r.process_temperature_k:.1f}K, Speed={r.rotational_speed_rpm:.0f} rpm, "
                f"Torque={r.torque_nm:.1f} Nm, Tool Wear={r.tool_wear_min:.1f} min."
            )
            if r.machine_failure is True:
                facts.append("Latest sensor record carries a confirmed historical machine_failure=True label.")
            elif r.machine_failure is False:
                facts.append("Latest sensor record has machine_failure=False (no confirmed failure recorded).")
        else:
            facts.append("No sensor readings found in PostgreSQL for this machine.")

        prev_anoms = [
            {"id": a.id, "score": a.anomaly_score, "severity": a.severity, "explanation": a.explanation}
            for a in anomalies
        ]
        prev_preds = [
            {"id": p.id, "probability": p.failure_probability, "risk_level": p.risk_level}
            for p in predictions
        ]
        maint_hist = [
            {"id": m.id, "title": m.title, "type": m.maintenance_type, "outcome": m.outcome}
            for m in maintenance
        ]

    ws_manager.broadcast_sync(
        "investigation_progress",
        {
            "investigation_id": state.get("investigation_id"),
            "machine_id": machine_id,
            "node": "machine_context_retrieval",
            "status": "running",
        },
    )

    return {
        "machine_context": machine_ctx,
        "latest_reading": latest_reading,
        "previous_anomalies": prev_anoms,
        "previous_predictions": prev_preds,
        "maintenance_history": maint_hist,
        "observed_facts": facts,
        "node_history": history,
    }
