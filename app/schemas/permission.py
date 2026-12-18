from uuid import UUID

from app.shared.status import Status

from pydantic import BaseModel, ConfigDict


class PermissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    display_name: str
    code: str
    is_visible: bool
    status: Status
