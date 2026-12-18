
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, rate_limit_dependency
from app.db.session import get_db
from app.ingestion.service import (
    get_ingestion_job,
    ingest_csv_for_machine,
    ingest_rest_sensor_reading,
    list_ingestion_jobs,
)
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.ingestion import (
    DatasetImportResponse,
    IngestionSummaryResponse,
    RestSensorPayload,
)
from app.schemas.machine import SensorReadingResponse
from app.utils.files import read_and_validate_upload

router = APIRouter(prefix="/ingestion", tags=["Dataset Ingestion"], dependencies=[Depends(rate_limit_dependency)])


@router.post("/upload", response_model=IngestionSummaryResponse, status_code=status.HTTP_201_CREATED)
async def upload_csv_dataset(
    factory_id: int = Form(...),
    machine_id: int = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content, _, file_hash = await read_and_validate_upload(file, allowed_extensions={".csv"})
    job, errors = ingest_csv_for_machine(
        db=db,
        factory_id=factory_id,
        machine_id=machine_id,
        filename=file.filename or "dataset.csv",
        file_bytes=content,
        file_hash=file_hash,
        user=current_user,
    )
    return IngestionSummaryResponse(
        job=DatasetImportResponse.model_validate(job),
        message=(
            f"Ingested {job.imported_rows} rows "
            f"(duplicates skipped: {job.duplicate_rows}, invalid rows: {job.invalid_rows})."
        ),
        sample_errors=errors[:10],
    )


@router.post("/rest", response_model=SensorReadingResponse, status_code=status.HTTP_201_CREATED)
def ingest_rest_telemetry(
    payload: RestSensorPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return ingest_rest_sensor_reading(db, payload, current_user)


@router.get("/jobs", response_model=PaginatedResponse[DatasetImportResponse])
def list_jobs(
    factory_id: int | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_ingestion_jobs(db, current_user, factory_id=factory_id, page=page, page_size=page_size)


@router.get("/jobs/{job_id}", response_model=DatasetImportResponse)
def get_job(
    job_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_ingestion_job(db, job_id, current_user)
