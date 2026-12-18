from datetime import UTC, datetime
from pathlib import Path

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AppError
from app.core.redis_client import redis_manager
from app.core.security import UserRole
from app.ingestion.csv_validator import AI4ICSVIngestor
from app.models.dataset import DatasetImport
from app.models.factory import Factory
from app.models.machine import SensorReading
from app.models.user import User
from app.schemas.ingestion import RestSensorPayload
from app.services.audit_service import record_audit_log
from app.services.factory_service import get_factory_or_404
from app.services.machine_service import get_machine_or_404
from app.utils.pagination import paginate_query


def ingest_csv_for_machine(
    db: Session,
    factory_id: int,
    machine_id: int,
    filename: str,
    file_bytes: bytes,
    file_hash: str,
    user: User,
) -> tuple[DatasetImport, list[dict]]:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot upload datasets.", status.HTTP_403_FORBIDDEN)

    factory = get_factory_or_404(db, factory_id, user)
    machine = get_machine_or_404(db, machine_id, user)
    if machine.factory_id != factory.id:
        raise AppError("Machine does not belong to the specified factory.", status.HTTP_400_BAD_REQUEST)

    ingestor = AI4ICSVIngestor()
    validation = ingestor.parse_and_validate(file_bytes)

    # Save raw CSV artifact for provenance
    uploads_dir = settings.DATA_DIR / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}_{Path(filename).name}"
    (uploads_dir / safe_name).write_bytes(file_bytes)

    job = DatasetImport(
        factory_id=factory.id,
        machine_id=machine.id,
        uploaded_by_id=user.id,
        filename=filename,
        file_hash=file_hash,
        source_type="csv",
        status="processing",
        total_rows=validation.total_rows,
        imported_rows=0,
        duplicate_rows=validation.duplicate_rows,
        invalid_rows=validation.invalid_rows,
        error_summary={"errors": validation.errors} if validation.errors else None,
        provenance_metadata={
            "stored_path": str(uploads_dir / safe_name),
            "timestamp_provenance": "No synthetic timestamps generated; AI4I historical dataset.",
        },
    )
    db.add(job)
    db.flush()

    # Check existing UDIs for this machine to avoid cross-upload duplicates
    existing_udis = set(
        db.execute(
            select(SensorReading.udi).where(
                SensorReading.machine_id == machine.id,
                SensorReading.udi.is_not(None),
            )
        )
        .scalars()
        .all()
    )

    batch: list[SensorReading] = []
    skipped_db_dups = 0
    for row in validation.valid_rows:
        if row.udi is not None and row.udi in existing_udis:
            skipped_db_dups += 1
            continue
        if row.udi is not None:
            existing_udis.add(row.udi)

        batch.append(
            SensorReading(
                machine_id=machine.id,
                dataset_import_id=job.id,
                udi=row.udi,
                product_id=row.product_id,
                product_type=row.product_type,
                air_temperature_k=row.air_temperature_k,
                process_temperature_k=row.process_temperature_k,
                rotational_speed_rpm=row.rotational_speed_rpm,
                torque_nm=row.torque_nm,
                tool_wear_min=row.tool_wear_min,
                machine_failure=row.machine_failure,
                twf=row.twf,
                hdf=row.hdf,
                pwf=row.pwf,
                osf=row.osf,
                rnf=row.rnf,
                is_simulated=False,
                source="csv",
                simulated_timestamp=None,
                extra_metadata=row.extra_metadata,
            )
        )

    # Batch insert in chunks of 1000
    chunk_size = 1000
    for start in range(0, len(batch), chunk_size):
        db.add_all(batch[start : start + chunk_size])
        db.flush()

    job.imported_rows = len(batch)
    job.duplicate_rows += skipped_db_dups
    job.status = "completed_with_errors" if job.invalid_rows > 0 else "completed"
    job.completed_at = datetime.now(UTC)

    record_audit_log(
        db,
        action="ingestion.csv_upload",
        resource_type="dataset_import",
        resource_id=job.id,
        user_id=user.id,
        factory_id=factory.id,
        details={
            "filename": filename,
            "total_rows": job.total_rows,
            "imported_rows": job.imported_rows,
            "duplicate_rows": job.duplicate_rows,
            "invalid_rows": job.invalid_rows,
        },
    )
    db.commit()
    db.refresh(job)
    redis_manager.cache_delete_prefix("dashboard:")
    return job, validation.errors


def ingest_rest_sensor_reading(
    db: Session,
    payload: RestSensorPayload,
    user: User,
) -> SensorReading:
    if user.role == UserRole.VIEWER.value:
        raise AppError("Viewers cannot ingest telemetry.", status.HTTP_403_FORBIDDEN)
    machine = get_machine_or_404(db, payload.machine_id, user)
    reading = SensorReading(
        machine_id=machine.id,
        product_id=payload.product_id,
        product_type=payload.product_type,
        air_temperature_k=payload.air_temperature_k,
        process_temperature_k=payload.process_temperature_k,
        rotational_speed_rpm=payload.rotational_speed_rpm,
        torque_nm=payload.torque_nm,
        tool_wear_min=payload.tool_wear_min,
        is_simulated=payload.is_simulated,
        source=payload.source,
        simulated_timestamp=datetime.now(UTC) if payload.is_simulated else None,
        extra_metadata=payload.extra_metadata,
    )
    db.add(reading)
    db.commit()
    db.refresh(reading)
    redis_manager.cache_delete_prefix("dashboard:")
    return reading


def list_ingestion_jobs(
    db: Session, user: User, factory_id: int | None = None, page: int = 1, page_size: int = 20
) -> dict:
    stmt = (
        select(DatasetImport)
        .join(Factory, Factory.id == DatasetImport.factory_id)
        .order_by(DatasetImport.created_at.desc())
    )
    if user.role != UserRole.ADMIN.value:
        stmt = stmt.where((Factory.owner_id == user.id) | (Factory.is_shared.is_(True)))
    if factory_id is not None:
        stmt = stmt.where(DatasetImport.factory_id == factory_id)
    return paginate_query(db, stmt, page=page, page_size=page_size)


def get_ingestion_job(db: Session, job_id: int, user: User) -> DatasetImport:
    job = db.execute(select(DatasetImport).where(DatasetImport.id == job_id)).scalar_one_or_none()
    if not job:
        raise AppError("Ingestion job not found.", status.HTTP_404_NOT_FOUND)
    get_factory_or_404(db, job.factory_id, user)
    return job
