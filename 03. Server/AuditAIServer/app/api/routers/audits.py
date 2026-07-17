import time
from fastapi import APIRouter, Query, Depends, HTTPException
from fastapi.responses import StreamingResponse
import io
from fastapi.responses import JSONResponse
from typing import Optional, List, Annotated
from sqlalchemy.orm import Session 
from datetime import date, datetime
from app.db.session import get_db

from app.core.messages import MESSAGES

from app.db.models import AuditSchedule, Profile, StationAuditAssignment
from app.services.audit_service import audit_service
from app.services.automatic_audit_scheduler import automatic_audit_scheduler
from app.services.export_service import build_audit_excel
from app.services.video_service import video_service
from app.schemas.audit_schemas import (
    AuditExecutionRequest,
    AuditExportRow,
    AuditFilterRequest,
    AuditPageRequest,
    AuditPageResponse,
    AuditResponse,
    AuditSlotResponse,
    AuditStatisticsResponse,
    InspectionCorrectionRequest,
    InspectionDetailResponse,
)
from app.api.deps import RoleChecker

router = APIRouter()
allowed_access = RoleChecker(["admin", "auditor"])
admin_access = RoleChecker(["admin"])


def ensure_filter_access(db: Session, current_user: Profile, filters: AuditFilterRequest):
    if current_user.role == "admin":
        return

    if filters.station_id is not None:
        permission_check = db.query(StationAuditAssignment).filter(
            StationAuditAssignment.auditor_id == current_user.id,
            StationAuditAssignment.station_id == filters.station_id
        )
        if filters.audit_type_id:
            permission_check = permission_check.filter(
                StationAuditAssignment.audit_type_id == filters.audit_type_id
            )
        if permission_check.first():
            return
    else:
        any_assignment = db.query(StationAuditAssignment).filter(
            StationAuditAssignment.auditor_id == current_user.id
        ).first()
        if any_assignment:
            return

    raise HTTPException(status_code=403, detail=MESSAGES["A004"])


def get_audits_for_filters(db: Session, current_user: Profile, filters: AuditFilterRequest):
    ensure_filter_access(db, current_user, filters)
    return audit_service.get_filtered_audits(
        db=db,
        user=current_user,
        station_id=filters.station_id,
        audit_type_id=filters.audit_type_id,
        start_date=filters.start_date,
        end_date=filters.end_date,
        status=filters.status,
        correction_status=filters.correction_status
    )


@router.post(
    "/execute/{station_id}/{audit_type_id}", 
    summary="Run Hourly Audit",
    responses={
        404: {"description": MESSAGES["A003"]["detail"]},
        200: {"description": MESSAGES["S004"]["detail"]},
    }
)
def execute_audit(
    station_id: int,
    audit_type_id: int,
    data: AuditExecutionRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    schedule_obj = db.query(AuditSchedule).filter(
        AuditSchedule.station_id == station_id,
        AuditSchedule.audit_type_id == audit_type_id,
        AuditSchedule.scheduled_hour == data.hour,
        AuditSchedule.is_active.is_(True),
    ).first()
    
    if not schedule_obj:
        raise HTTPException(status_code=404, detail=MESSAGES["A003"])
    result, status_code = audit_service.run_full_audit(
        db,
        station_id,
        audit_type_id,
        data.date,
        schedule_obj,
        execution_mode="manual_retry",
    )
    return JSONResponse(status_code=status_code, content=result)

@router.post(
    "/execute-full-day/{station_id}/{audit_type_id}",
    summary="Run Full-Day Audit",
    responses={
        404: {"description": MESSAGES["A003"]["detail"]},
        200: {"description": MESSAGES["S004"]["detail"]},
    }
)
async def execute_full_day(
    station_id: int,
    audit_type_id: int,
    data: AuditExecutionRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    result, status_code = await audit_service.run_daily_audit(db, station_id, audit_type_id, data.date)
    return JSONResponse(content=result, status_code=status_code)

@router.get(
    "/{inspection_id}/image", 
    tags=["Audits"],
    summary="Get Audit Frame Image",
    responses={
        404: {"description": f"{MESSAGES['A006']['detail']} / {MESSAGES['A007']['detail']}"},
        403: {"description": MESSAGES["A004"]["detail"]}
    }
)
def get_audit_image(
    inspection_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    inspection = audit_service.get_inspection_by_id(db, inspection_id)
    if not inspection:
        raise HTTPException(
            status_code=404, 
            detail=MESSAGES["A006"]
        )

    frame_bytes = video_service.get_frame_as_bytes(
        inspection.screenshot_url, 
        inspection.video_minute
    )
    
    if not frame_bytes:
        raise HTTPException(
            status_code=404, 
            detail=MESSAGES["A007"]
        )

    return StreamingResponse(
        io.BytesIO(frame_bytes), 
        media_type="image/jpeg"
    )
    
@router.post(
    "/list", 
    response_model=List[AuditResponse], 
    tags=["Audits"],
    responses={
        403: {"description": MESSAGES["A004"]["detail"]}
    }
)
def list_audits(
    filters: AuditFilterRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    if current_user.role != "admin":
        if filters.station_id is not None:
            # Specific station requested — verify the auditor has access to it
            permission_check = db.query(StationAuditAssignment).filter(
                StationAuditAssignment.auditor_id == current_user.id,
                StationAuditAssignment.station_id == filters.station_id
            )
            if filters.audit_type_id:
                permission_check = permission_check.filter(
                    StationAuditAssignment.audit_type_id == filters.audit_type_id
                )
            if not permission_check.first():
                raise HTTPException(
                    status_code=403,
                    detail=MESSAGES["A004"]
                )
        else:
            # "Todas" selected — verify the auditor has at least one assignment
            any_assignment = db.query(StationAuditAssignment).filter(
                StationAuditAssignment.auditor_id == current_user.id
            ).first()
            if not any_assignment:
                raise HTTPException(
                    status_code=403,
                    detail=MESSAGES["A004"]
                )

    audits = audit_service.get_filtered_audits(
        db=db,
        user=current_user,
        station_id=filters.station_id,
        audit_type_id=filters.audit_type_id,
        start_date=filters.start_date,
        end_date=filters.end_date,
        status=filters.status,
        correction_status=filters.correction_status
    )

    for audit in audits:
        audit.screenshot_url = f"/api/audit/{audit.id}/image"

    return audits


@router.post(
    "/page",
    response_model=AuditPageResponse,
    tags=["Audits"],
    responses={403: {"description": MESSAGES["A004"]["detail"]}},
)
def page_audits(
    filters: AuditPageRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)],
):
    ensure_filter_access(db, current_user, filters)
    return audit_service.get_paginated_audits(
        db=db,
        user=current_user,
        page=filters.page,
        page_size=filters.page_size,
        sort_by=filters.sort_by,
        sort_direction=filters.sort_direction,
        station_id=filters.station_id,
        audit_type_id=filters.audit_type_id,
        start_date=filters.start_date,
        end_date=filters.end_date,
        status=filters.status,
        correction_status=filters.correction_status,
    )


@router.post(
    "/statistics",
    response_model=AuditStatisticsResponse,
    tags=["Audits"],
    responses={403: {"description": MESSAGES["A004"]["detail"]}},
)
def audit_statistics(
    filters: AuditFilterRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)],
):
    ensure_filter_access(db, current_user, filters)
    return audit_service.get_audit_statistics(
        db=db,
        user=current_user,
        station_id=filters.station_id,
        audit_type_id=filters.audit_type_id,
        start_date=filters.start_date,
        end_date=filters.end_date,
        status=filters.status,
        correction_status=filters.correction_status,
    )


@router.post(
    "/export-preview",
    response_model=List[AuditExportRow],
    tags=["Audits"]
)
def preview_audit_export(
    filters: AuditFilterRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    audits = get_audits_for_filters(db, current_user, filters)
    return audit_service.build_export_rows(audits)[:25]


@router.post(
    "/export-excel",
    tags=["Audits"]
)
def export_audits_to_excel(
    filters: AuditFilterRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    audits = get_audits_for_filters(db, current_user, filters)
    rows = audit_service.build_export_rows(audits)
    workbook = build_audit_excel(rows)
    filename = f"reporte_incidentes_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"

    return StreamingResponse(
        workbook,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'}
    )


@router.delete(
    "/samples",
    tags=["Audits"],
    responses={
        403: {"description": MESSAGES["U001"]["detail"]}
    }
)
def clear_audit_samples(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(admin_access)]
):
    deleted = audit_service.clear_inspection_samples(db)
    return {
        **MESSAGES["S000"],
        **deleted,
    }


@router.get(
    "/automatic-processing/status",
    tags=["Audits"]
)
def automatic_processing_status(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    allowed_pairs = None
    if current_user.role != "admin":
        assignments = db.query(
            StationAuditAssignment.station_id,
            StationAuditAssignment.audit_type_id,
        ).filter(
            StationAuditAssignment.auditor_id == current_user.id,
            StationAuditAssignment.status == "ACTIVE",
        ).all()
        allowed_pairs = {
            (assignment.station_id, assignment.audit_type_id)
            for assignment in assignments
        }

    return automatic_audit_scheduler.get_status(allowed_pairs)


@router.get(
    "/slots",
    response_model=List[AuditSlotResponse],
    tags=["Audits"],
    responses={
        403: {"description": MESSAGES["A004"]["detail"]}
    }
)
def list_audit_slots(
    station_id: int,
    audit_type_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)],
    inspection_date: date = Query(...)
):
    ensure_filter_access(
        db,
        current_user,
        AuditFilterRequest(
            station_id=station_id,
            audit_type_id=audit_type_id,
            start_date=inspection_date,
            end_date=inspection_date,
        ),
    )
    audits = audit_service.get_existing_slots(db, station_id, audit_type_id, inspection_date)
    return [
        {
            "inspection_id": audit.id,
            "inspection_date": audit.inspection_date,
            "schedule_id": audit.schedule_id,
            "scheduled_hour": audit.schedule.scheduled_hour if audit.schedule else None,
            "status": audit.status_id,
        }
        for audit in audits
    ]


@router.get(
    "/{inspection_id}/details", 
    response_model=InspectionDetailResponse,
    responses={
        404: {"description": MESSAGES["A002"]["detail"]},
        403: {"description": MESSAGES["A004"]["detail"]}
    }
)
def get_details(
    inspection_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    inspection = audit_service.get_inspection_by_id(db, inspection_id)
    if not inspection:
        raise HTTPException(status_code=404, detail=MESSAGES["A002"])
    
    if current_user.role != "admin":
        has_access = db.query(StationAuditAssignment).filter(
            StationAuditAssignment.station_id == inspection.station_id,
            StationAuditAssignment.audit_type_id == inspection.audit_type_id,
            StationAuditAssignment.auditor_id == current_user.id
        ).first()

        if not has_access:
            raise HTTPException(
                status_code=403, 
                detail=MESSAGES["A004"]
            )
    
    return {
        "inspection_id": inspection.id,
        "video_url": inspection.screenshot_url,
        "trays": [
            {
                "detail_id": d.id,
                "category_name": d.category.name,
                "status": d.ai_status
            } for d in inspection.details
        ]
    }

@router.put(
    "/{inspection_id}/correct",
    responses={
        404: {"description": MESSAGES["A002"]["detail"]},
        403: {"description": MESSAGES["A005"]["detail"]}
    }
)
def correct_inspection(
    inspection_id: int,
    data: InspectionCorrectionRequest,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[Profile, Depends(allowed_access)]
):
    inspection = audit_service.get_inspection_by_id(db, inspection_id)
    if not inspection:
        raise HTTPException(status_code=404, detail=MESSAGES["A002"])
    
    if current_user.role != "admin":
        has_access = db.query(StationAuditAssignment).filter(
            StationAuditAssignment.station_id == inspection.station_id,
            StationAuditAssignment.audit_type_id == inspection.audit_type_id,
            StationAuditAssignment.auditor_id == current_user.id
        ).first()

        if not has_access:
            raise HTTPException(
                status_code=403, 
                detail=MESSAGES["A005"]
            )
    
    _ = audit_service.update_inspection_correction(
        db=db, 
        inspection_id=inspection_id, 
        user_id=current_user.id, 
        data=data
    )
    return JSONResponse(status_code=200, content=MESSAGES["S001"])
