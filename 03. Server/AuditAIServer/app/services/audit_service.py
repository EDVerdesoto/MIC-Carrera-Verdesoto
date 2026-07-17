import os
import time 
from fastapi import HTTPException
import pytz
import asyncio  
import numpy as np
from datetime import date, datetime, time as datetime_time
from sqlalchemy.orm import Session, joinedload, selectinload
from sqlalchemy import and_, case, exists, func, text
from typing import Optional

from app.core.messages import MESSAGES
from app.schemas.audit_schemas import InspectionCorrectionRequest
from app.services.video_service import video_service
from app.services.yolo_service import yolo_service
from app.services.food_analysis import FoodColorAnalyzer

from app.db.models import (
    Inspection, 
    InspectionDetails, 
    StationAuditAssignment, 
    AuditSchedule, 
    Profile, 
    FoodCategory,
    Station,
    AuditType,
)
from app.db.session import SessionLocal

class AuditService:
    def __init__(self):
        self.analyzer = FoodColorAnalyzer("config_food.json")
        self.tz_name = os.getenv("APP_TIMEZONE", "UTC")
        self.tz = pytz.timezone(self.tz_name)

    def _debug_enabled(self):
        return os.getenv("AUDIT_DEBUG_ANALYSIS", "false").lower() in {"1", "true", "yes", "on"}

    def _format_detection_summary(self, detections):
        if not detections:
            return "none"
        return "; ".join(
            f"{det.get('tray_id')}:{det.get('ingredient')}"
            f" conf={det.get('confidence')}"
            f" bbox={det.get('coords')}"
            for det in detections
        )

    def _debug_yolo_attempt(
        self,
        station_id,
        audit_type_id,
        inspection_date,
        schedule,
        attempt,
        second,
        yolo_res,
        status_yolo,
    ):
        detections = yolo_res.get("detections", []) if isinstance(yolo_res, dict) else []
        detected_count = yolo_res.get("detected_count", len(detections)) if isinstance(yolo_res, dict) else 0
        detail = yolo_res.get("detail") if isinstance(yolo_res, dict) else yolo_res

        if not self._debug_enabled():
            return
        print(
            "AUDIT DEBUG YOLO: "
            f"station={station_id} audit_type={audit_type_id} "
            f"date={inspection_date} hour={schedule.scheduled_hour} "
            f"attempt={attempt} second={second} http_status={status_yolo} "
            f"detected={detected_count}/9 detail={detail}"
        )
        print(f"AUDIT DEBUG YOLO DETECTIONS: {self._format_detection_summary(detections)}")

    def _debug_hsv_results(
        self,
        station_id,
        audit_type_id,
        inspection_date,
        schedule,
        second,
        detections,
        analysis_results,
        global_status,
    ):
        if not self._debug_enabled():
            return
        print(
            "AUDIT DEBUG HSV SUMMARY: "
            f"station={station_id} audit_type={audit_type_id} "
            f"date={inspection_date} hour={schedule.scheduled_hour} second={second} "
            f"yolo_trays={len(detections)} analyzed_trays={len(analysis_results)} "
            f"global_status={global_status}"
        )
        for res in analysis_results:
            print(
                "AUDIT DEBUG HSV TRAY: "
                f"ingredient={res.get('ingredient')} "
                f"percentage={res.get('ai_percentage')} "
                f"threshold={res.get('min_threshold')} "
                f"status={res.get('ai_status')} "
                f"yolo_conf={res.get('confidence_yolo')} "
                f"bbox={res.get('coords')}"
            )

    def _parse_inspection_date(self, fecha: str) -> date:
        naive_date = datetime.strptime(fecha, "%Y-%m-%d")
        return self.tz.localize(naive_date).date()

    def _slot_datetime(self, date_obj: date, scheduled_hour: int):
        return self.tz.localize(datetime.combine(date_obj, datetime_time(hour=scheduled_hour)))

    def _is_future_slot(self, date_obj: date, scheduled_hour: int) -> bool:
        return self._slot_datetime(date_obj, scheduled_hour) > datetime.now(self.tz)

    def find_existing_slot(
        self,
        db: Session,
        station_id: int,
        audit_type_id: int,
        inspection_date: date,
        schedule_id: int,
    ):
        return db.query(Inspection).filter(
            Inspection.station_id == station_id,
            Inspection.audit_type_id == audit_type_id,
            Inspection.inspection_date == inspection_date,
            Inspection.schedule_id == schedule_id,
        ).first()

    def validate_slot_can_run(
        self,
        db: Session,
        station_id: int,
        audit_type_id: int,
        inspection_date: date,
        schedule: AuditSchedule,
        execution_mode: str = "automatic",
    ):
        if self._is_future_slot(inspection_date, schedule.scheduled_hour):
            return {
                **MESSAGES["A009"],
                "status": "SKIPPED",
                "hour": schedule.scheduled_hour,
            }, 400

        existing = self.find_existing_slot(
            db, station_id, audit_type_id, inspection_date, schedule.id
        )
        retryable_statuses = {
            "automatic": {"ERROR"},
            "manual_retry": {"ERROR", "NO_VIDEO"},
            "manual_full_day": set(),
        }.get(execution_mode, set())

        if execution_mode == "manual_retry" and (
            existing is None or existing.status_id not in retryable_statuses
        ):
            return {
                **MESSAGES["A011"],
                "status": "SKIPPED",
                "hour": schedule.scheduled_hour,
                "inspection_id": existing.id if existing else None,
                "current_status": existing.status_id if existing else None,
            }, 409

        if existing:
            if existing.status_id in retryable_statuses:
                print(
                    "AUDIT RETRY: "
                    f"mode={execution_mode} station={station_id} audit_type={audit_type_id} "
                    f"date={inspection_date} hour={schedule.scheduled_hour} "
                    f"previous_status={existing.status_id}"
                )
                return None, None
            return {
                **MESSAGES["A008"],
                "status": "SKIPPED",
                "hour": schedule.scheduled_hour,
                "inspection_id": existing.id,
            }, 409

        return None, None

    def get_or_create_schedule(self, db: Session, station_id: int, audit_type_id: int, scheduled_hour: int):
        schedule = db.query(AuditSchedule).filter(
            AuditSchedule.station_id == station_id,
            AuditSchedule.audit_type_id == audit_type_id,
            AuditSchedule.scheduled_hour == scheduled_hour,
        ).first()
        if schedule:
            return schedule

        schedule = AuditSchedule(
            station_id=station_id,
            audit_type_id=audit_type_id,
            scheduled_hour=scheduled_hour,
        )
        db.add(schedule)
        db.commit()
        db.refresh(schedule)
        return schedule

    def get_auto_audit_schedules(self, db: Session):
        """Return every active configured sample hour for an active assignment."""
        active_assignment = exists().where(
            and_(
                StationAuditAssignment.station_id == AuditSchedule.station_id,
                StationAuditAssignment.audit_type_id == AuditSchedule.audit_type_id,
                StationAuditAssignment.status == "ACTIVE",
            )
        )
        return db.query(AuditSchedule).filter(
            AuditSchedule.is_active.is_(True),
            active_assignment,
        ).order_by(
            AuditSchedule.station_id,
            AuditSchedule.audit_type_id,
            AuditSchedule.scheduled_hour,
        ).all()

    def get_last_terminal_auto_date(self, db: Session, schedule: AuditSchedule, eligible_end: date):
        """Returns the latest non-retryable result; NO_VIDEO is terminal and ERROR is not."""
        return db.query(func.max(Inspection.inspection_date)).filter(
            Inspection.station_id == schedule.station_id,
            Inspection.audit_type_id == schedule.audit_type_id,
            Inspection.schedule_id == schedule.id,
            Inspection.inspection_date <= eligible_end,
            Inspection.status_id != "ERROR",
        ).scalar()

    def get_first_retryable_auto_date(self, db: Session, schedule: AuditSchedule, eligible_end: date):
        return db.query(func.min(Inspection.inspection_date)).filter(
            Inspection.station_id == schedule.station_id,
            Inspection.audit_type_id == schedule.audit_type_id,
            Inspection.schedule_id == schedule.id,
            Inspection.inspection_date <= eligible_end,
            Inspection.status_id == "ERROR",
        ).scalar()

    def run_full_audit(
        self,
        db: Session,
        station_id: int,
        audit_type_id: int,
        fecha: str,
        schedule: AuditSchedule,
        execution_mode: str = "automatic",
    ):
        station_obj = db.query(Station).filter(Station.id == station_id).first()
        current_model = yolo_service.get_model_version()
        inspection_date_obj = self._parse_inspection_date(fecha)
        blocked_result, blocked_status = self.validate_slot_can_run(
            db,
            station_id,
            audit_type_id,
            inspection_date_obj,
            schedule,
            execution_mode=execution_mode,
        )
        if blocked_result:
            print(
                "AUDIT BLOCKED: "
                f"station={station_id} audit_type={audit_type_id} "
                f"date={inspection_date_obj} hour={schedule.scheduled_hour} "
                f"code={blocked_result.get('code')}"
            )
            return blocked_result, blocked_status
        
        video_url = video_service.get_video_url_from_api(station_obj, fecha, schedule.scheduled_hour)
        
        if not video_url:
            print(f"HOUR {schedule.scheduled_hour}:00 -> No video.")
            persist_res = self._persist_inspection(
                db, station_id, audit_type_id, inspection_date_obj, 
                schedule.id, "NO_VIDEO", current_model,
                retry_statuses=self._retry_statuses_for_mode(execution_mode),
            )
            return persist_res, 200

        jumps, max_jumps, burst_size = 0, 15, 5
        valid_frame, valid_second, detections = None, 0, []
        last_attempted_second, total_attempts = 0, 0
        attempted_seconds = []

        while jumps < max_jumps:
            burst = video_service.capture_burst_frames(
                video_url,
                burst_size=burst_size,
                avoid_seconds=attempted_seconds
            )
            for frame, second in burst:
                total_attempts += 1
                last_attempted_second = second
                attempted_seconds.append(second)
                yolo_res, status_yolo = yolo_service.detect_trays(frame)
                self._debug_yolo_attempt(
                    station_id,
                    audit_type_id,
                    inspection_date_obj,
                    schedule,
                    total_attempts,
                    second,
                    yolo_res,
                    status_yolo,
                )
                candidate_detections = yolo_res.get("detections", []) if isinstance(yolo_res, dict) else []
                if status_yolo == 200 and len(candidate_detections) == 9:
                    valid_frame, valid_second, detections = frame, second, candidate_detections
                    break
            if valid_frame is not None: break
            jumps += 1

        if valid_frame is None:
            categories = db.query(FoodCategory).limit(9).all()
            dummy_details = [
                {
                    "category_id": cat.id,
                    "ai_percentage": 0.0,
                    "ai_status": "FAIL",
                    "confidence_yolo": 0.0,
                    "coords": {"xmin": 0, "ymin": 0, "xmax": 0, "ymax": 0}
                } for cat in categories
            ]

            return self._persist_inspection(
                db, station_id, audit_type_id, inspection_date_obj, schedule.id, 
                "ERROR", current_model, second=last_attempted_second, 
                url=f"{video_url}#t={last_attempted_second}", details=dummy_details,
                retry_statuses=self._retry_statuses_for_mode(execution_mode),
            ), 400

        analysis_results = self.analyzer.analyze_full_station(valid_frame, detections, db)
        global_status = "INCIDENT" if any(res["ai_status"] == "FAIL" for res in analysis_results) else "NORMAL"
        self._debug_hsv_results(
            station_id,
            audit_type_id,
            inspection_date_obj,
            schedule,
            valid_second,
            detections,
            analysis_results,
            global_status,
        )

        return self._persist_inspection(
            db, station_id, audit_type_id, inspection_date_obj, schedule.id, 
            global_status, current_model, valid_second, f"{video_url}#t={valid_second}", analysis_results,
            retry_statuses=self._retry_statuses_for_mode(execution_mode),
        ), 200

    def _retry_statuses_for_mode(self, execution_mode: str):
        if execution_mode == "manual_retry":
            return {"ERROR", "NO_VIDEO"}
        if execution_mode == "automatic":
            return {"ERROR"}
        return set()

    async def run_daily_audit(self, db: Session, station_id: int, audit_type_id: int, fecha: str):
        start_time_global = time.time()

        inspection_date = self._parse_inspection_date(fecha)
        existing_slots = self.get_existing_slots(db, station_id, audit_type_id, inspection_date)
        if existing_slots:
            retryable_hours = [
                {
                    "hour": slot.schedule.scheduled_hour if slot.schedule else None,
                    "status": slot.status_id,
                    "inspection_id": slot.id,
                }
                for slot in existing_slots
                if slot.status_id in {"ERROR", "NO_VIDEO"}
            ]
            return {
                **MESSAGES["A010"],
                "status": "SKIPPED",
                "retryable_hours": retryable_hours,
            }, 409

        schedules = db.query(AuditSchedule).filter(
            AuditSchedule.station_id == station_id,
            AuditSchedule.audit_type_id == audit_type_id,
            AuditSchedule.is_active.is_(True),
        ).order_by(AuditSchedule.scheduled_hour).all()
        
        if not schedules:
            return MESSAGES["A003"], 404

        def thread_wrapper(schedule_obj):
            slot_start = time.time()
            thread_db = SessionLocal() 
            try:
                result, status_code = self.run_full_audit(
                    thread_db,
                    station_id,
                    audit_type_id,
                    fecha,
                    schedule_obj,
                    execution_mode="manual_full_day",
                )
                return {
                    "hour": schedule_obj.scheduled_hour,
                    "status": result.get("status"),
                    "code": result.get("code"),
                    "http_status": status_code,
                    "inspection_id": result.get("inspection_id"),
                    "processing_time": round(time.time() - slot_start, 2),
                    "detail": result.get("detail")
                    or (MESSAGES["S000"]["detail"] if result.get("status") != "error" else result.get("message"))
                }
            except Exception as e:
                return {"hour": schedule_obj.scheduled_hour, "status": "error", "detail": str(e)}
            finally:
                thread_db.close()

        loop = asyncio.get_running_loop()
        tasks = [
            loop.run_in_executor(None, thread_wrapper, sch) 
            for sch in schedules
        ]
        
        summary = await asyncio.gather(*tasks)

        station = db.query(Station).filter(Station.id == station_id).first()
        return {
            "station": station.name if station else "Unknown",
            "date": fecha,
            "total_processing_time_sec": round(time.time() - start_time_global, 2),
            "summary_by_hour": sorted(summary, key=lambda x: x["hour"])
        }, 200
        
    def _persist_inspection(
        self,
        db,
        station_id,
        audit_type_id,
        date_obj,
        schedule_id,
        status,
        model,
        second=0.0,
        url="N/A",
        details=None,
        retry_statuses=None,
    ):
        try:
            retry_statuses = {"ERROR"} if retry_statuses is None else set(retry_statuses)
            existing = self.find_existing_slot(db, station_id, audit_type_id, date_obj, schedule_id)
            if existing and existing.status_id not in retry_statuses:
                return {
                    **MESSAGES["A008"],
                    "status": "SKIPPED",
                    "inspection_id": existing.id,
                }

            if existing:
                inspection = existing
                inspection.status_id = status
                inspection.model_version = model
                inspection.video_minute = float(second)
                inspection.screenshot_url = url
                inspection.details.clear()
                db.flush()
            else:
                inspection = Inspection(
                    station_id=station_id,
                    audit_type_id=audit_type_id,
                    inspection_date=date_obj,
                    schedule_id=schedule_id,
                    status_id=status,
                    model_version=model,
                    video_minute=float(second),
                    screenshot_url=url
                )
                db.add(inspection)
                db.flush()

            if details:
                for res in details:
                    db.add(InspectionDetails(
                        inspection_id=inspection.id,
                        category_id=res["category_id"],
                        ai_percentage=res.get("ai_percentage", 0.0),
                        ai_status=res.get("ai_status", "FAIL"),
                        confidence_yolo=res.get("confidence_yolo", 0.0), 
                        bbox_xmin=res["coords"]["xmin"], 
                        bbox_ymin=res["coords"]["ymin"],
                        bbox_xmax=res["coords"]["xmax"], 
                        bbox_ymax=res["coords"]["ymax"]
                    ))

            db.commit()
            return {"status": status, "inspection_id": inspection.id}
        except Exception as e:
            db.rollback()
            return {"status": "error", "message": str(e)}

    def _apply_audit_filters(self, query, user: Profile, station_id=None, audit_type_id=None,
                             start_date=None, end_date=None, status=None, correction_status=None):
        if station_id:
            query = query.filter(Inspection.station_id == station_id)
        if audit_type_id:
            query = query.filter(Inspection.audit_type_id == audit_type_id)

        if user.role != "admin":
            permission = exists().where(
                and_(
                    StationAuditAssignment.auditor_id == user.id,
                    StationAuditAssignment.station_id == Inspection.station_id,
                    StationAuditAssignment.audit_type_id == Inspection.audit_type_id,
                    StationAuditAssignment.status == "ACTIVE",
                )
            )
            query = query.filter(permission)

        if start_date:
            query = query.filter(Inspection.inspection_date >= start_date)
        if end_date:
            query = query.filter(Inspection.inspection_date <= end_date)
        if status:
            query = query.filter(Inspection.status_id == status)
        if correction_status:
            query = query.filter(Inspection.correction_status == correction_status)
        return query

    def get_audit_statistics(self, db: Session, user: Profile, station_id=None,
                             audit_type_id=None, start_date=None, end_date=None,
                             status=None, correction_status=None):
        query = db.query(
            func.count(Inspection.id).label("total"),
            func.count(Inspection.id).filter(Inspection.status_id == "NORMAL").label("normal"),
            func.count(Inspection.id).filter(Inspection.status_id == "INCIDENT").label("incident"),
            func.count(Inspection.id).filter(Inspection.status_id == "ERROR").label("error"),
            func.count(Inspection.id).filter(Inspection.status_id == "NO_VIDEO").label("no_video"),
            func.count(Inspection.id).filter(Inspection.correction_status == "PENDING").label("pending"),
            func.count(Inspection.id).filter(Inspection.correction_status == "CHECKED").label("checked"),
            func.count(Inspection.id).filter(Inspection.correction_status == "CORRECTED").label("corrected"),
        )
        row = self._apply_audit_filters(
            query, user, station_id, audit_type_id, start_date, end_date, status, correction_status
        ).one()
        return {
            "total": int(row.total or 0),
            "by_status": {
                "NORMAL": int(row.normal or 0),
                "INCIDENT": int(row.incident or 0),
                "ERROR": int(row.error or 0),
                "NO_VIDEO": int(row.no_video or 0),
            },
            "by_correction_status": {
                "PENDING": int(row.pending or 0),
                "CHECKED": int(row.checked or 0),
                "CORRECTED": int(row.corrected or 0),
            },
        }

    def get_paginated_audits(self, db: Session, user: Profile, *, page: int, page_size: int,
                             sort_by: str, sort_direction: str, station_id=None,
                             audit_type_id=None, start_date=None, end_date=None,
                             status=None, correction_status=None):
        defect_count = func.count(InspectionDetails.id).filter(
            InspectionDetails.ai_status == "FAIL"
        ).label("defect_count")
        detected_defects = func.array_agg(func.distinct(FoodCategory.name)).filter(
            InspectionDetails.ai_status == "FAIL"
        ).label("detected_defects")

        query = db.query(
            Inspection.id.label("inspection_id"),
            Inspection.inspection_date,
            Inspection.status_id.label("status"),
            Inspection.correction_status,
            Inspection.corrected_at,
            Inspection.schedule_id,
            Station.name.label("station_name"),
            AuditType.name.label("audit_type_name"),
            Profile.full_name.label("corrected_by_name"),
            AuditSchedule.scheduled_hour,
            detected_defects,
            defect_count,
            func.count().over().label("total_count"),
            func.sum(case((Inspection.status_id == "NORMAL", 1), else_=0)).over().label("normal_count"),
            func.sum(case((Inspection.status_id == "INCIDENT", 1), else_=0)).over().label("incident_count"),
            func.sum(case((Inspection.status_id == "ERROR", 1), else_=0)).over().label("error_count"),
            func.sum(case((Inspection.status_id == "NO_VIDEO", 1), else_=0)).over().label("no_video_count"),
            func.sum(case((Inspection.correction_status == "PENDING", 1), else_=0)).over().label("pending_count"),
            func.sum(case((Inspection.correction_status == "CHECKED", 1), else_=0)).over().label("checked_count"),
            func.sum(case((Inspection.correction_status == "CORRECTED", 1), else_=0)).over().label("corrected_count"),
        ).join(
            Station, Station.id == Inspection.station_id
        ).join(
            AuditType, AuditType.id == Inspection.audit_type_id
        ).outerjoin(
            Profile, Profile.id == Inspection.corrected_by
        ).outerjoin(
            AuditSchedule, AuditSchedule.id == Inspection.schedule_id
        ).outerjoin(
            InspectionDetails, InspectionDetails.inspection_id == Inspection.id
        ).outerjoin(
            FoodCategory, FoodCategory.id == InspectionDetails.category_id
        )
        query = self._apply_audit_filters(
            query, user, station_id, audit_type_id, start_date, end_date, status, correction_status
        ).group_by(
            Inspection.id,
            Station.name,
            AuditType.name,
            Profile.full_name,
            AuditSchedule.scheduled_hour,
        )

        sort_columns = {
            "station_name": Station.name,
            "defects": defect_count,
            "status": Inspection.status_id,
            "correction_status": Inspection.correction_status,
            "corrected_by_name": Profile.full_name,
            "corrected_at": Inspection.corrected_at,
        }
        direction = "asc" if sort_direction == "asc" else "desc"
        if sort_by == "datetime":
            ordering = [
                getattr(Inspection.inspection_date, direction)(),
                getattr(AuditSchedule.scheduled_hour, direction)(),
                getattr(Inspection.id, direction)(),
            ]
        else:
            primary = sort_columns.get(sort_by, Inspection.inspection_date)
            ordering = [
                getattr(primary, direction)().nullslast(),
                Inspection.inspection_date.desc(),
                Inspection.id.desc(),
            ]

        rows = query.order_by(*ordering).offset((page - 1) * page_size).limit(page_size).all()
        items = []
        for row in rows:
            defects = [name for name in (row.detected_defects or []) if name]
            items.append({
                "inspection_id": row.inspection_id,
                "screenshot_url": f"/api/audit/{row.inspection_id}/image",
                "inspection_date": row.inspection_date,
                "station_name": row.station_name,
                "audit_type_name": row.audit_type_name,
                "detected_defects": defects,
                "status": row.status,
                "correction_status": row.correction_status,
                "corrected_by_name": row.corrected_by_name,
                "corrected_at": row.corrected_at,
                "schedule_id": row.schedule_id,
                "scheduled_hour": row.scheduled_hour,
            })
        first_row = rows[0] if rows else None
        statistics = {
            "total": int(first_row.total_count or 0) if first_row else 0,
            "by_status": {
                "NORMAL": int(first_row.normal_count or 0) if first_row else 0,
                "INCIDENT": int(first_row.incident_count or 0) if first_row else 0,
                "ERROR": int(first_row.error_count or 0) if first_row else 0,
                "NO_VIDEO": int(first_row.no_video_count or 0) if first_row else 0,
            },
            "by_correction_status": {
                "PENDING": int(first_row.pending_count or 0) if first_row else 0,
                "CHECKED": int(first_row.checked_count or 0) if first_row else 0,
                "CORRECTED": int(first_row.corrected_count or 0) if first_row else 0,
            },
        }
        total = statistics["total"]
        return {
            "items": items,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": max(1, (total + page_size - 1) // page_size),
            "statistics": statistics,
        }

    def get_filtered_audits(self, db: Session, user: Profile, station_id: Optional[int] = None, 
                            audit_type_id: Optional[int] = None,
                            start_date: Optional[date] = None, end_date: Optional[date] = None,
                            status: Optional[str] = None, correction_status: Optional[str] = None):
        
        query = db.query(Inspection).options(
            joinedload(Inspection.station),   
            joinedload(Inspection.audit_type),
            selectinload(Inspection.details).joinedload(InspectionDetails.category),
            joinedload(Inspection.user_corrector),
            joinedload(Inspection.schedule)
        )
        query = self._apply_audit_filters(
            query, user, station_id, audit_type_id, start_date, end_date, status, correction_status
        )
        return query.order_by(Inspection.inspection_date.desc()).all()

    def get_existing_slots(self, db: Session, station_id: int, audit_type_id: int, inspection_date: date):
        return db.query(Inspection).options(
            joinedload(Inspection.schedule)
        ).filter(
            Inspection.station_id == station_id,
            Inspection.audit_type_id == audit_type_id,
            Inspection.inspection_date == inspection_date,
        ).all()

    def build_export_rows(self, audits):
        rows = []
        for audit in audits:
            failed_ingredients = [
                detail.category.name
                for detail in audit.details
                if detail.ai_status == "FAIL" and detail.category
            ]
            rows.append({
                "incident_status": audit.status_id,
                "incident_type": 910 if audit.status_id == "INCIDENT" else 0,
                "capture_url": audit.screenshot_url or "",
                "observation": ", ".join(failed_ingredients),
                "analyst": audit.user_corrector.full_name if audit.user_corrector else "",
            })
        return rows

    def clear_inspection_samples(self, db: Session):
        inspection_count = db.query(Inspection).count()
        detail_count = db.query(InspectionDetails).count()
        db.execute(text("TRUNCATE TABLE public.inspection_details, public.inspection RESTART IDENTITY CASCADE"))
        db.commit()
        return {
            "deleted_inspections": inspection_count,
            "deleted_inspection_details": detail_count,
        }

    def get_inspection_by_id(self, db: Session, inspection_id: int):
        return db.query(Inspection).options(
            joinedload(Inspection.details).joinedload(InspectionDetails.category)
        ).filter(Inspection.id == inspection_id).first()

    def update_inspection_correction(self, db: Session, inspection_id: int, user_id: str, data: InspectionCorrectionRequest):
        inspection = db.query(Inspection).filter(Inspection.id == inspection_id).first()
        if not inspection:
            raise HTTPException(status_code=404, detail=MESSAGES["A002"])

        has_changes = False

        if data.trays:
            for tray_update in data.trays:
                detail = db.query(InspectionDetails).filter(
                    InspectionDetails.id == tray_update.detail_id,
                    InspectionDetails.inspection_id == inspection_id
                ).first()

                if detail and detail.ai_status != tray_update.new_status:
                    detail.ai_status = tray_update.new_status
                    detail.is_corrected = True
                    has_changes = True

        db.flush()

        any_fail = db.query(InspectionDetails).filter(
            InspectionDetails.inspection_id == inspection_id,
            InspectionDetails.ai_status == "FAIL"
        ).first()

        new_global_status = "INCIDENT" if any_fail else "NORMAL"

        inspection.status_id = new_global_status
        
        if data.new_second is not None:
            base_url = inspection.screenshot_url.split('#')[0]
            inspection.video_minute = float(data.new_second)
            inspection.screenshot_url = f"{base_url}#t={data.new_second}" 
            has_changes = True

        old_notes = inspection.correction_notes or ""
        new_notes = data.correction_notes or ""
        if old_notes != new_notes:
            has_changes = True

        inspection.corrected_by = user_id
        inspection.corrected_at = datetime.now(self.tz)
        inspection.correction_notes = data.correction_notes
        
        if has_changes:
            inspection.correction_status = "CORRECTED"
        elif inspection.correction_status != "CORRECTED":
            inspection.correction_status = "CHECKED"
            
        db.commit()
        db.refresh(inspection)
        return inspection
    
audit_service = AuditService()
