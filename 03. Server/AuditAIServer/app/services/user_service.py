from fastapi import HTTPException
import os
from supabase import create_client, Client
from sqlalchemy.orm import Session
from app.db.models import Profile
from dotenv import load_dotenv

from app.core.messages import MESSAGES

from app.db.models import Profile, StationAuditAssignment, Station


load_dotenv()

class UserService:
    def __init__(self):
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
        self.supabase: Client = create_client(url, key)

    def get_all_users(self, db: Session):
        return db.query(Profile).all()

    def create_new_user(self, email: str, password: str, full_name: str, role: str = "auditor"):
        res = self.supabase.auth.admin.create_user({
            "email": email,
            "password": password,
            "email_confirm": True,
            "user_metadata": {"full_name": full_name},
            "app_metadata": {"role": role} # Metadata for security
        })
        return res

    def update_user_role(self, db: Session, user_id: str, new_role: str):
        user_profile = db.query(Profile).filter(Profile.id == user_id).first()
        if not user_profile:
            raise HTTPException(status_code=404, detail=MESSAGES["U002"]) 
        user_profile.role = new_role
        db.commit()
        return user_profile

    def delete_user(self, user_id: str):
        return self.supabase.auth.admin.delete_user(user_id)

    def assign_station(self, db: Session, user_id: str, station_id: int, audit_type_id: int):
        already_assigned = db.query(StationAuditAssignment).filter(
            StationAuditAssignment.station_id == station_id,
            StationAuditAssignment.audit_type_id == audit_type_id,
            StationAuditAssignment.auditor_id == user_id
        ).first()

        if already_assigned:
            already_assigned.status = "ACTIVE"
            db.commit()
            return already_assigned
        
        new_assignment = StationAuditAssignment(
            auditor_id=user_id,
            station_id=station_id,
            audit_type_id=audit_type_id,
            status="ACTIVE"
        )
        
        db.add(new_assignment)
        db.commit()
        db.refresh(new_assignment)
        return new_assignment

    def remove_station_assignment(self, db: Session, user_id: str, station_id: int, audit_type_id: int):
        assignment = db.query(StationAuditAssignment).filter(
            StationAuditAssignment.station_id == station_id,
            StationAuditAssignment.audit_type_id == audit_type_id,
            StationAuditAssignment.auditor_id == user_id
        ).first()

        if not assignment:
            raise HTTPException(status_code=404, detail=MESSAGES["U003"])

        db.delete(assignment)
        db.commit()
        return True
    
user_service = UserService()