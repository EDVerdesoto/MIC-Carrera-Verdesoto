from pydantic import BaseModel, ConfigDict
from typing import Optional
from uuid import UUID

class StatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    name: str
    description: Optional[str] = None

class AuditTypeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: Optional[str] = None
    methodology: Optional[str] = None
    samples_per_slot: int
    is_active: bool

class StationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    company: Optional[str] = None

class ScheduleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    station_id: int
    audit_type_id: int
    scheduled_hour: int
    is_active: bool = True

class AssignmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    station_id: int
    audit_type_id: int
    auditor_id: UUID
    status: str
