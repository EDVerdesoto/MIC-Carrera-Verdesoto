from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List, Annotated
from app.db.session import get_db
from app.api.deps import RoleChecker
from app.db.models import Profile
from app.services.catalog_service import catalog_service
from app.schemas.catalog_schemas import (
    StatusResponse, 
    StationResponse, 
    AuditTypeResponse, 
    ScheduleResponse, 
    AssignmentResponse
)

router = APIRouter()
allowed_access = RoleChecker(["admin", "auditor"])

DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Profile, Depends(allowed_access)]

@router.get("/statuses", response_model=List[StatusResponse])
def list_statuses(db: DbSession):
    return catalog_service.get_all_statuses(db)

@router.get("/stations", response_model=List[StationResponse])
def list_stations(db: DbSession):
    return catalog_service.get_all_stations(db)

@router.get("/audit-types", response_model=List[AuditTypeResponse])
def list_audit_types(db: DbSession):
    return catalog_service.get_all_audit_types(db)

@router.get("/schedules/{station_id}/{audit_type_id}", response_model=List[ScheduleResponse])
def list_schedules(
    station_id: int, 
    audit_type_id: int, 
    db: DbSession, 
    user: CurrentUser
):
    return catalog_service.get_schedules_by_config(db, station_id, audit_type_id)

@router.get("/assignments", response_model=List[AssignmentResponse])
def list_assignments(db: DbSession, user: CurrentUser):
    return catalog_service.get_all_assignments(db)