from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, Date, ForeignKey, Text, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
from .session import Base

class FoodCategory(Base):
    __tablename__ = "food_category"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True)
    min_threshold = Column(Float, default=60.0) 
    
    details = relationship("InspectionDetails", back_populates="category")

class InspectionStatus(Base):
    __tablename__ = "inspection_status"
    id = Column(String(20), primary_key=True)
    name = Column(String(50), nullable=False)
    description = Column(Text)

# --- Perfiles de Usuario ---

class Profile(Base):
    __tablename__ = "profiles"
    id = Column(UUID(as_uuid=True), primary_key=True) 
    full_name = Column(Text)
    role = Column(String(20), default="auditor")
    
    corrections = relationship(
        "Inspection", 
        foreign_keys="[Inspection.corrected_by]", 
        back_populates="user_corrector"
    )

# --- Estructura de Auditoría ---

class AuditType(Base):
    __tablename__ = "audit_type"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text)
    methodology = Column(Text) 
    samples_per_slot = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)

    assignments = relationship("StationAuditAssignment", back_populates="audit_type")

class Station(Base):
    __tablename__ = "station"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    company = Column(String(100))
    gritsee_station_name = Column(String(50), nullable=False)
    gritsee_location_id = Column(String(100), nullable=False)
    
    assignments = relationship("StationAuditAssignment", back_populates="station")

# --- TABLA DE PERMISOS (EQUIPOS) ---

class StationAuditAssignment(Base):
    __tablename__ = "station_audit_assignment"
    __table_args__ = (
        Index(
            "ix_assignment_auditor_status_config",
            "auditor_id",
            "status",
            "station_id",
            "audit_type_id",
        ),
    )
    id = Column(Integer, primary_key=True, index=True)
    station_id = Column(Integer, ForeignKey("station.id", ondelete="CASCADE"))
    audit_type_id = Column(Integer, ForeignKey("audit_type.id", ondelete="CASCADE"))
    auditor_id = Column(UUID(as_uuid=True), ForeignKey("profiles.id"))
    base_video_url = Column(Text)
    status = Column(String(20), default="ACTIVE")

    station = relationship("Station", back_populates="assignments")
    audit_type = relationship("AuditType", back_populates="assignments")
    auditor = relationship("Profile")

# --- TABLA DE HORARIOS GLOBALES ---

class AuditSchedule(Base):
    __tablename__ = "audit_schedule"
    __table_args__ = (
        UniqueConstraint("station_id", "audit_type_id", "scheduled_hour", name="uq_audit_schedule_slot"),
        Index(
            "ix_audit_schedule_active_config",
            "is_active",
            "station_id",
            "audit_type_id",
            "scheduled_hour",
        ),
    )
    id = Column(Integer, primary_key=True)
    station_id = Column(Integer, ForeignKey("station.id", ondelete="CASCADE"))
    audit_type_id = Column(Integer, ForeignKey("audit_type.id", ondelete="CASCADE"))
    scheduled_hour = Column(Integer, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)

    station = relationship("Station")
    audit_type = relationship("AuditType")

# --- TABLA DE INSPECCIONES (RECURSO COMPARTIDO) ---

class Inspection(Base):
    __tablename__ = "inspection"
    __table_args__ = (
        UniqueConstraint("station_id", "audit_type_id", "inspection_date", "schedule_id", name="uq_inspection_audit_slot"),
        Index("ix_inspection_date_id", "inspection_date", "id"),
        Index("ix_inspection_status_date", "status_id", "inspection_date"),
        Index("ix_inspection_correction_date", "correction_status", "inspection_date"),
    )
    
    id = Column(Integer, primary_key=True, index=True)
    station_id = Column(Integer, ForeignKey("station.id", ondelete="CASCADE"))
    audit_type_id = Column(Integer, ForeignKey("audit_type.id", ondelete="CASCADE"))
    
    inspection_date = Column(Date, nullable=False) 
    schedule_id = Column(Integer, ForeignKey("audit_schedule.id", ondelete="SET NULL"))
    status_id = Column(String(20), ForeignKey("inspection_status.id"), default="NORMAL")
    video_minute = Column(Float, nullable=False)
    screenshot_url = Column(Text, nullable=False)
    model_version = Column(String(100)) 
    created_at = Column(DateTime, default=datetime.utcnow)

    correction_status = Column(String(20), ForeignKey("inspection_status.id"), default="PENDING")
    corrected_by = Column(UUID(as_uuid=True), ForeignKey("profiles.id", ondelete="SET NULL"), nullable=True)
    corrected_at = Column(DateTime, nullable=True)
    correction_notes = Column(Text, nullable=True)

    # Relaciones
    station = relationship("Station")
    audit_type = relationship("AuditType")
    schedule = relationship("AuditSchedule")
    ai_status_obj = relationship("InspectionStatus", foreign_keys=[status_id])
    correction_status_obj = relationship("InspectionStatus", foreign_keys=[correction_status])
    
    user_corrector = relationship(
        "Profile", 
        foreign_keys=[corrected_by], 
        back_populates="corrections"
    )
    details = relationship("InspectionDetails", back_populates="inspection", cascade="all, delete-orphan")

class InspectionDetails(Base):
    __tablename__ = "inspection_details"
    __table_args__ = (
        Index("ix_inspection_details_inspection_status", "inspection_id", "ai_status"),
    )
    
    id = Column(Integer, primary_key=True, index=True)
    inspection_id = Column(Integer, ForeignKey("inspection.id", ondelete="CASCADE"))
    category_id = Column(Integer, ForeignKey("food_category.id", ondelete="CASCADE"))
    
    ai_percentage = Column(Float)
    ai_status = Column(String(20))
    confidence_yolo = Column(Float)
    bbox_xmin = Column(Integer)
    bbox_ymin = Column(Integer)
    bbox_xmax = Column(Integer)
    bbox_ymax = Column(Integer)
    is_corrected = Column(Boolean, default=False)

    inspection = relationship("Inspection", back_populates="details")
    category = relationship("FoodCategory", back_populates="details")
