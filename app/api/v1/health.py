from fastapi import APIRouter
from pydantic import BaseModel

from app.shared.responses import ApiResponse

router = APIRouter()


class HealthData(BaseModel):
    status: str = "ok"


@router.get("/health", response_model=ApiResponse[HealthData])
def health() -> ApiResponse[HealthData]:
    return ApiResponse(message="Service is healthy", data=HealthData())
