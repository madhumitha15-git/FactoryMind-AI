import json
from typing import Any

from fastapi import status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.redis_client import redis_manager
from app.core.security import UserRole
from app.ml.inference.anomaly_detector import anomaly_detector
from app.ml.inference.health_assessor import MachineHealthAssessor
from app.ml.inference.predictor import failure_predictor
from app.models.factory import Factory
from app.models.investigation import ApprovalRequest
from app.models.machine import Machine, SensorReading
from app.models.prediction import AnomalyEvent, MLModelVersion, PredictionResult
from app.models.user import User
from app.schemas.machine import MachineHealthResponse, SensorReadingResponse
from app.schemas.prediction import AnomalyDetectionRequest, FailurePredictionRequest
from app.services.factory_service import user_can_access_factory
from app.services.machine_service import get_machine_or_404
from app.utils.pagination import paginate_query


def sync_model_versions_from_disk(db: Session) -> list[MLModelVersion]:
    """Ensure trained model metadata JSON files on disk are registered in PostgreSQL."""
    registered: list[MLModelVersion] = []
    meta_files = [
        settings.ML_MODELS_DIR / "failure_model_metadata.json",
        settings.ML_MODELS_DIR / "anomaly_model_metadata.json",
    ]
    for meta_path in meta_files:
        if not meta_path.exists():
            continue
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        existing = db.execute(
            select(MLModelVersion).where(
                MLModelVersion.model_name == meta["model_name"],
                MLModelVersion.version == meta["version"],
            )
        ).scalar_one_or_none()
        if existing:
            registered.append(existing)
            continue

        # Deactivate older versions of same model_type
        olds = db.execute(
            select(MLModelVersion).where(
                MLModelVersion.model_type == meta["model_type"],
                MLModelVersion.is_active.is_(True),
            )
        ).scalars().all()
        for old in olds:
            old.is_active = False

        mv = MLModelVersion(
            model_name=meta["model_name"],
            model_type=meta["model_type"],
            version=meta["version"],
            algorithm=meta.get("selected_algorithm") or meta.get("algorithm", "unknown"),
            artifact_path=meta["artifact_path"],
            feature_columns=meta["feature_columns"],
            metrics=meta.get("selected_metrics") or meta.get("metrics", {}),
            training_dataset_info=meta.get("dataset_info"),
            is_active=True,
        )
        db.add(mv)
        db.flush()
        registered.append(mv)

    if registered:
        db.commit()
    return registered


def _resolve_reading_input(
    db: Session,
    machine: Machine,
    sensor_reading_id: int | None,
    features: Any | None,
) -> tuple[dict[str, Any], SensorReading | None]:
    if features is not None:
        return features.model_dump(), None

    if sensor_reading_id is not None:
        reading = db.execute(
            select(SensorReading).where(
                SensorReading.id == sensor_reading_id,
                SensorReading.machine_id == machine.id,
            )
        ).scalar_one_or_none()
        if not reading:
            raise AppError("Sensor reading not found for this machine.", status.HTTP_404_NOT_FOUND)
    else:
        reading = db.execute(
            select(SensorReading)
            .where(SensorReading.machine_id == machine.id)
            .order_by(SensorReading.id.desc())
            .limit(1)
        ).scalar_one_or_none()
        if not reading:
            raise AppError(
                "No sensor readings available for this machine. Import telemetry or supply features.",
                status.HTTP_400_BAD_REQUEST,
                "no_sensor_readings",
            )

    return {
        "product_type": reading.product_type or "M",
        "air_temperature_k": reading.air_temperature_k,
        "process_temperature_k": reading.process_temperature_k,
        "rotational_speed_rpm": reading.rotational_speed_rpm,
        "torque_nm": reading.torque_nm,
        "tool_wear_min": reading.tool_wear_min,
    }, reading


def run_failure_prediction(
    db: Session,
    payload: FailurePredictionRequest,
    user: User,
) -> PredictionResult:
    machine = get_machine_or_404(db, payload.machine_id, user)
    reading_dict, reading_obj = _resolve_reading_input(
        db, machine, payload.sensor_reading_id, payload.features
    )
    sync_model_versions_from_disk(db)

    pred_out = failure_predictor.predict(reading_dict)

    # Also compute anomaly score when available so health score reflects both signals
    if anomaly_detector.is_ready():
        anom_out = anomaly_detector.detect(reading_dict)
        anom_score = anom_out["anomaly_score"]
        is_anom = anom_out["is_anomaly"]
    else:
        anom_score = machine.latest_anomaly_score or 0.0
        is_anom = False

    recent_anoms = int(
        db.execute(
            select(func.count(AnomalyEvent.id)).where(
                AnomalyEvent.machine_id == machine.id,
                AnomalyEvent.is_anomaly.is_(True),
            )
        ).scalar_one()
        or 0
    )

    health = MachineHealthAssessor.assess(
        reading=reading_dict,
        failure_probability=pred_out["failure_probability"],
        anomaly_score=anom_score,
        is_anomaly=is_anom,
        recent_anomaly_count=recent_anoms,
        current_status=machine.status,
    )

    mv = db.execute(
        select(MLModelVersion).where(
            MLModelVersion.model_type == "failure_prediction",
            MLModelVersion.is_active.is_(True),
        )
    ).scalar_one_or_none()

    is_sim = payload.is_simulated or (reading_obj.is_simulated if reading_obj else False)
    result = PredictionResult(
        machine_id=machine.id,
        sensor_reading_id=reading_obj.id if reading_obj else None,
        model_version_id=mv.id if mv else None,
        failure_probability=pred_out["failure_probability"],
        predicted_failure=pred_out["predicted_failure"],
        risk_level=health["risk_level"],
        health_score=health["health_score"],
        shap_values=pred_out["shap_values"],
        top_features=pred_out["top_features"],
        explanation_summary=pred_out["explanation_summary"],
        is_simulated=is_sim,
    )
    db.add(result)

    machine.latest_failure_probability = pred_out["failure_probability"]
    machine.health_score = health["health_score"]
    machine.risk_level = health["risk_level"]
    machine.status = health["derived_status"]
    if anomaly_detector.is_ready():
        machine.latest_anomaly_score = anom_score

    db.commit()
    db.refresh(result)
    redis_manager.cache_delete_prefix("dashboard:")
    return result


def run_anomaly_detection(
    db: Session,
    payload: AnomalyDetectionRequest,
    user: User,
) -> AnomalyEvent:
    machine = get_machine_or_404(db, payload.machine_id, user)
    reading_dict, reading_obj = _resolve_reading_input(
        db, machine, payload.sensor_reading_id, payload.features
    )
    sync_model_versions_from_disk(db)

    anom_out = anomaly_detector.detect(reading_dict)
    mv = db.execute(
        select(MLModelVersion).where(
            MLModelVersion.model_type == "anomaly_detection",
            MLModelVersion.is_active.is_(True),
        )
    ).scalar_one_or_none()

    is_sim = payload.is_simulated or (reading_obj.is_simulated if reading_obj else False)
    event = AnomalyEvent(
        machine_id=machine.id,
        sensor_reading_id=reading_obj.id if reading_obj else None,
        model_version_id=mv.id if mv else None,
        anomaly_score=anom_out["anomaly_score"],
        is_anomaly=anom_out["is_anomaly"],
        severity=anom_out["severity"],
        unusual_sensors=anom_out["unusual_sensors"],
        explanation=anom_out["explanation"],
        is_simulated=is_sim,
    )
    db.add(event)

    machine.latest_anomaly_score = anom_out["anomaly_score"]
    if anom_out["is_anomaly"] and machine.status == "operational":
        machine.status = "warning"
        if anom_out["severity"] == "critical":
            machine.risk_level = "high"

    db.commit()
    db.refresh(event)
    redis_manager.cache_delete_prefix("dashboard:")
    return event


def get_machine_health_assessment(db: Session, machine_id: int, user: User) -> MachineHealthResponse:
    machine = get_machine_or_404(db, machine_id, user)

    latest_reading = db.execute(
        select(SensorReading)
        .where(SensorReading.machine_id == machine.id)
        .order_by(SensorReading.id.desc())
        .limit(1)
    ).scalar_one_or_none()

    latest_pred = db.execute(
        select(PredictionResult)
        .where(PredictionResult.machine_id == machine.id)
        .order_by(PredictionResult.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    latest_anom = db.execute(
        select(AnomalyEvent)
        .where(AnomalyEvent.machine_id == machine.id)
        .order_by(AnomalyEvent.detected_at.desc())
        .limit(1)
    ).scalar_one_or_none()

    recent_anom_count = int(
        db.execute(
            select(func.count(AnomalyEvent.id)).where(
                AnomalyEvent.machine_id == machine.id,
                AnomalyEvent.is_anomaly.is_(True),
            )
        ).scalar_one()
        or 0
    )

    if latest_reading:
        reading_dict = {
            "product_type": latest_reading.product_type or "M",
            "air_temperature_k": latest_reading.air_temperature_k,
            "process_temperature_k": latest_reading.process_temperature_k,
            "rotational_speed_rpm": latest_reading.rotational_speed_rpm,
            "torque_nm": latest_reading.torque_nm,
            "tool_wear_min": latest_reading.tool_wear_min,
        }
        fail_prob = (
            latest_pred.failure_probability
            if latest_pred
            else (machine.latest_failure_probability or 0.0)
        )
        anom_score = (
            latest_anom.anomaly_score
            if latest_anom
            else (machine.latest_anomaly_score or 0.0)
        )
        is_anom = bool(latest_anom.is_anomaly) if latest_anom else False

        health = MachineHealthAssessor.assess(
            reading=reading_dict,
            failure_probability=fail_prob,
            anomaly_score=anom_score,
            is_anomaly=is_anom,
            recent_anomaly_count=recent_anom_count,
            current_status=machine.status,
        )
        return MachineHealthResponse(
            machine_id=machine.id,
            machine_code=machine.machine_code,
            machine_name=machine.name,
            status=machine.status,
            health_score=health["health_score"],
            risk_level=health["risk_level"],
            failure_probability=fail_prob if latest_pred else None,
            anomaly_score=anom_score if latest_anom else None,
            is_anomaly_detected=is_anom,
            confirmed_failure_in_latest_reading=latest_reading.machine_failure,
            supporting_evidence=health["supporting_evidence"],
            recommended_next_action=health["recommended_next_action"],
            thresholds_applied=health["thresholds_applied"],
            latest_reading=SensorReadingResponse.model_validate(latest_reading),
            top_shap_features=latest_pred.top_features if latest_pred and latest_pred.top_features else [],
        )

    return MachineHealthResponse(
        machine_id=machine.id,
        machine_code=machine.machine_code,
        machine_name=machine.name,
        status=machine.status,
        health_score=machine.health_score,
        risk_level=machine.risk_level,
        failure_probability=machine.latest_failure_probability,
        anomaly_score=machine.latest_anomaly_score,
        is_anomaly_detected=False,
        confirmed_failure_in_latest_reading=None,
        supporting_evidence=["No telemetry ingested yet for this machine."],
        recommended_next_action="Upload AI4I CSV telemetry or ingest sensor readings to assess health.",
        thresholds_applied={},
        latest_reading=None,
        top_shap_features=[],
    )


def list_predictions(
    db: Session,
    user: User,
    machine_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> dict:
    stmt = (
        select(PredictionResult)
        .join(Machine, Machine.id == PredictionResult.machine_id)
        .join(Factory, Factory.id == Machine.factory_id)
        .order_by(PredictionResult.created_at.desc())
    )
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == user.id) | (Factory.is_shared.is_(True)))
    if machine_id is not None:
        stmt = stmt.where(PredictionResult.machine_id == machine_id)
    return paginate_query(db, stmt, page=page, page_size=page_size)


def list_models(db: Session) -> list[MLModelVersion]:
    sync_model_versions_from_disk(db)
    return db.execute(select(MLModelVersion).order_by(MLModelVersion.trained_at.desc())).scalars().all()


def get_dashboard_overview(db: Session, user: User) -> dict[str, Any]:
    cache_key = f"dashboard:overview:{user.id}:{user.role}"
    cached = redis_manager.cache_get(cache_key)
    if cached is not None:
        return cached

    factories = db.execute(select(Factory)).scalars().all()
    accessible_factories = [f for f in factories if user_can_access_factory(user, f)]
    factory_ids = [f.id for f in accessible_factories]

    if not factory_ids:
        empty = {
            "total_factories": 0,
            "total_machines": 0,
            "operational_machines": 0,
            "warning_machines": 0,
            "critical_machines": 0,
            "under_maintenance_machines": 0,
            "offline_machines": 0,
            "total_predictions": 0,
            "high_risk_predictions": 0,
            "anomalies_detected": 0,
            "pending_approvals": 0,
            "risk_distribution": [],
            "failure_prediction_distribution": [],
            "factory_health_overview": [],
            "sensor_trends": [],
            "anomaly_timeline": [],
        }
        return empty

    machines = (
        db.execute(select(Machine).where(Machine.factory_id.in_(factory_ids)))
        .scalars()
        .all()
    )
    machine_ids = [m.id for m in machines]

    status_counts = {"operational": 0, "warning": 0, "critical": 0, "under_maintenance": 0, "offline": 0}
    risk_counts = {"low": 0, "medium": 0, "high": 0, "critical": 0}
    for m in machines:
        status_counts[m.status] = status_counts.get(m.status, 0) + 1
        risk_counts[m.risk_level] = risk_counts.get(m.risk_level, 0) + 1

    preds = (
        db.execute(
            select(PredictionResult)
            .where(PredictionResult.machine_id.in_(machine_ids))
            .order_by(PredictionResult.created_at.desc())
            .limit(200)
        )
        .scalars()
        .all()
        if machine_ids
        else []
    )
    anoms = (
        db.execute(
            select(AnomalyEvent)
            .where(AnomalyEvent.machine_id.in_(machine_ids), AnomalyEvent.is_anomaly.is_(True))
            .order_by(AnomalyEvent.detected_at.desc())
            .limit(100)
        )
        .scalars()
        .all()
        if machine_ids
        else []
    )

    from app.models.investigation import InvestigationReport

    pending_approvals = int(
        db.execute(
            select(func.count(ApprovalRequest.id))
            .join(InvestigationReport, InvestigationReport.id == ApprovalRequest.investigation_id)
            .where(
                InvestigationReport.factory_id.in_(factory_ids),
                ApprovalRequest.status == "pending",
            )
        ).scalar_one()
        or 0
    )

    readings = (
        db.execute(
            select(SensorReading)
            .where(SensorReading.machine_id.in_(machine_ids))
            .order_by(SensorReading.id.desc())
            .limit(30)
        )
        .scalars()
        .all()
        if machine_ids
        else []
    )

    factory_health_overview = []
    for f in accessible_factories:
        fm = [m for m in machines if m.factory_id == f.id]
        avg_h = round(sum(m.health_score for m in fm) / len(fm), 2) if fm else 100.0
        factory_health_overview.append(
            {
                "factory_id": f.id,
                "factory_name": f.name,
                "machine_count": len(fm),
                "avg_health_score": avg_h,
                "critical_count": sum(1 for m in fm if m.status == "critical"),
            }
        )

    pred_buckets = {"0-25%": 0, "25-55%": 0, "55-80%": 0, "80-100%": 0}
    for p in preds:
        prob = p.failure_probability
        if prob < 0.25:
            pred_buckets["0-25%"] += 1
        elif prob < 0.55:
            pred_buckets["25-55%"] += 1
        elif prob < 0.80:
            pred_buckets["55-80%"] += 1
        else:
            pred_buckets["80-100%"] += 1

    payload = {
        "total_factories": len(accessible_factories),
        "total_machines": len(machines),
        "operational_machines": status_counts["operational"],
        "warning_machines": status_counts["warning"],
        "critical_machines": status_counts["critical"],
        "under_maintenance_machines": status_counts["under_maintenance"],
        "offline_machines": status_counts["offline"],
        "total_predictions": len(preds),
        "high_risk_predictions": sum(1 for p in preds if p.risk_level in {"high", "critical"}),
        "anomalies_detected": len(anoms),
        "pending_approvals": pending_approvals,
        "risk_distribution": [{"name": k.title(), "value": v} for k, v in risk_counts.items()],
        "failure_prediction_distribution": [
            {"bucket": k, "count": v} for k, v in pred_buckets.items()
        ],
        "factory_health_overview": factory_health_overview,
        "sensor_trends": [
            {
                "reading_id": r.id,
                "machine_id": r.machine_id,
                "torque_nm": r.torque_nm,
                "rotational_speed_rpm": r.rotational_speed_rpm,
                "tool_wear_min": r.tool_wear_min,
                "air_temperature_k": r.air_temperature_k,
                "process_temperature_k": r.process_temperature_k,
                "is_simulated": r.is_simulated,
            }
            for r in reversed(readings)
        ],
        "anomaly_timeline": [
            {
                "id": a.id,
                "machine_id": a.machine_id,
                "anomaly_score": a.anomaly_score,
                "severity": a.severity,
                "is_simulated": a.is_simulated,
                "detected_at": a.detected_at.isoformat(),
            }
            for a in reversed(anoms[:25])
        ],
    }
    redis_manager.cache_set(cache_key, payload, ttl_seconds=15)
    return payload
