from typing import Optional

from pydantic import BaseModel, EmailStr

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: Optional[str] = None
    full_name: Optional[str] = None
    
class UserCreateRequest(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: str = "auditor"

class RoleUpdateRequest(BaseModel):
    new_role: str

class StationAssignmentRequest(BaseModel):
    user_id: str
    station_id: int
    audit_type_id: int
