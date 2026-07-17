from pydantic import BaseModel, ConfigDict, Field, model_validator
from datetime import date, datetime
from typing import Dict, List, Literal, Optional

class AuditExecutionRequest(BaseModel):
    date: str
    hour: Optional[int] = None
    
class AuditFilterRequest(BaseModel):
    station_id: Optional[int] = None
    audit_type_id: Optional[int] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = None
    correction_status: Optional[str] = None

class AuditPageRequest(AuditFilterRequest):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)
    sort_by: Literal[
        "datetime",
        "station_name",
        "defects",
        "status",
        "correction_status",
        "corrected_by_name",
        "corrected_at",
    ] = "datetime"
    sort_direction: Literal["asc", "desc"] = "desc"

class AuditSlotResponse(BaseModel):
    inspection_id: int
    inspection_date: date
    schedule_id: Optional[int] = None
    scheduled_hour: Optional[int] = None
    status: str

class AuditExportRow(BaseModel):
    incident_status: str
    incident_type: int
    capture_url: str
    observation: str
    analyst: str

class AuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    inspection_id: int
    screenshot_url: str 
    inspection_date: date
    station_name: str
    audit_type_name: str
    detected_defects: List[str]
    status: str
    correction_status: str
    corrected_by_name: Optional[str] = None
    corrected_at: Optional[datetime] = None
    schedule_id: Optional[int] = None
    scheduled_hour: Optional[int] = None

    @model_validator(mode="before")
    @classmethod
    def transform_sqlalchemy_object(cls, data):
        if hasattr(data, "id"):
            return {
                "inspection_id": data.id,
                "screenshot_url": data.screenshot_url,
                "inspection_date": data.inspection_date,
                "station_name": data.station.name if data.station else "Desconocida",
                "audit_type_name": data.audit_type.name if data.audit_type else "No especificado",
                "detected_defects": [
                    d.category.name for d in data.details 
                    if d.ai_status == "FAIL"
                ] if data.details else [],
                "status": data.status_id,
                "correction_status": getattr(data, "correction_status", "PENDING"),
                "corrected_by_name": data.user_corrector.full_name if data.user_corrector else None,
                "corrected_at": data.corrected_at,
                "schedule_id": data.schedule_id,
                "scheduled_hour": data.schedule.scheduled_hour if data.schedule else None
            }
        return data

class AuditStatisticsResponse(BaseModel):
    total: int
    by_status: Dict[str, int]
    by_correction_status: Dict[str, int]

class AuditPageResponse(BaseModel):
    items: List[AuditResponse]
    page: int
    page_size: int
    total: int
    total_pages: int
    statistics: AuditStatisticsResponse
    
class TrayDetail(BaseModel):
    detail_id: int
    category_name: str
    status: str

class InspectionDetailResponse(BaseModel):
    inspection_id: int
    video_url: str
    trays: List[TrayDetail]

class TrayUpdate(BaseModel):
    detail_id: int
    new_status: str

class InspectionCorrectionRequest(BaseModel):
    new_second: Optional[float] = None
    correction_notes: Optional[str] = None
    trays: List[TrayUpdate]
