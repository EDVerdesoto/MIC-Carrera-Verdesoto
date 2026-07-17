from sqlalchemy.orm import Session

from app.core.messages import MESSAGES

from app.db.models import (
    InspectionStatus, 
    AuditType, 
    Station, 
    AuditSchedule, 
    StationAuditAssignment
)

class CatalogService:
    def get_all_statuses(self, db: Session):
        return db.query(InspectionStatus).all()

    def get_all_stations(self, db: Session):
        return db.query(Station).all()

    def get_all_audit_types(self, db: Session):
        return db.query(AuditType).all()

    def get_schedules_by_config(self, db: Session, station_id: int, audit_type_id: int):
        return db.query(AuditSchedule).filter(
            AuditSchedule.station_id == station_id,
            AuditSchedule.audit_type_id == audit_type_id,
            AuditSchedule.is_active.is_(True),
        ).order_by(AuditSchedule.scheduled_hour).all()

    def get_all_assignments(self, db: Session):
        return db.query(StationAuditAssignment).all()

catalog_service = CatalogService()
