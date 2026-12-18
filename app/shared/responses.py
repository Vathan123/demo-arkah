from typing import Generic, TypeVar

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

T = TypeVar("T")


class ErrorDetail(BaseModel):
    field: str
    message: str


class ErrorInfo(BaseModel):
    code: str
    details: list[ErrorDetail] = Field(default_factory=list)


class ApiResponse(BaseModel, Generic[T]):
    success: bool = True
    message: str
    data: T | None = None
    error: ErrorInfo | None = None
    meta: dict | None = None


def error_response(
    status_code: int,
    message: str,
    code: str,
    details: list[ErrorDetail] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    payload = ApiResponse[None](
        success=False, message=message, error=ErrorInfo(code=code, details=details or [])
    )
    return JSONResponse(status_code=status_code, content=jsonable_encoder(payload), headers=headers)
