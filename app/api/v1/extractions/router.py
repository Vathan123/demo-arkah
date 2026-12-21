from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, UploadFile
from sqlalchemy import func, select

from app.api.auth_dependencies import CurrentUser
from app.api.dependencies import DbSession
from app.models.sales import Extraction
from app.schemas.sales import ExtractionRead
from app.services import extraction_service as service
from app.shared.pagination import ListResponse, Pagination, pagination_meta
from app.shared.responses import ApiResponse
from app.services.enquiry_service import get_enquiry

router = APIRouter()


@router.post(
    "/enquiries/{enquiry_id}/extractions",
    response_model=ApiResponse[list[ExtractionRead]],
    status_code=202,
)
def upload_requirements(
    enquiry_id: UUID, files: Annotated[list[UploadFile], File()], db: DbSession, actor: CurrentUser
):
    return service.upload_requirements(enquiry_id, files, db, actor)


@router.get("/enquiries/{enquiry_id}/extractions", response_model=ListResponse[ExtractionRead])
def list_extractions(enquiry_id: UUID, db: DbSession, actor: CurrentUser, pagination: Pagination):
    get_enquiry(db, actor, enquiry_id)
    query = select(Extraction).where(Extraction.enquiry_id == enquiry_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(
        query.order_by(Extraction.sequence_number)
        .offset(pagination.offset)
        .limit(pagination.page_size)
    )
    return {
        "message": "Extractions retrieved",
        "data": [service.extraction_read(r) for r in rows],
        "meta": {"pagination": pagination_meta(pagination, total)},
    }


@router.get("/extractions/{extraction_id}", response_model=ApiResponse[ExtractionRead])
def get_extraction(extraction_id: UUID, db: DbSession, actor: CurrentUser):
    row, _ = service.get_extraction(db, actor, extraction_id)
    return {"message": "Extraction retrieved", "data": service.extraction_read(row)}


@router.post(
    "/extractions/{extraction_id}/retry",
    response_model=ApiResponse[ExtractionRead],
    status_code=202,
)
def retry_extraction(extraction_id: UUID, db: DbSession, actor: CurrentUser):
    row, enquiry = service.get_extraction(db, actor, extraction_id, lock=True)
    service.retry_extraction(db, actor, row, enquiry)
    return {"message": "Extraction queued for retry", "data": service.extraction_read(row)}
