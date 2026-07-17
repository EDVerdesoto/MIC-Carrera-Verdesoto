import os
import httpx
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from app.db.session import get_db

from app.core.messages import MESSAGES

from app.api.deps import RoleChecker, cache_profile, invalidate_profile_cache
from app.db.models import Profile
from app.services.user_service import user_service
from app.schemas.user_schemas import (
    UserCreateRequest, 
    RoleUpdateRequest, 
    StationAssignmentRequest, 
    UserLogin, 
    TokenResponse
)

router = APIRouter()

DbSession = Annotated[Session, Depends(get_db)]
AdminUser = Annotated[Profile, Depends(RoleChecker(["admin"]))]

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_ANON_KEY = os.getenv("SUPABASE_ANON_KEY")

@router.get(
    "/list", 
    summary="List all users",
    responses={403: {"description": MESSAGES["U001"]["detail"]}}
)
def list_users(
    db: DbSession, 
    current_user: AdminUser
):
    return user_service.get_all_users(db)

@router.post(
    "/create", 
    summary="Create new auditor or admin",
    responses={
        400: {"description": MESSAGES["U004"]["detail"]},
        403: {"description": MESSAGES["U001"]["detail"]}
    }
)
def create_user(
    data: UserCreateRequest, 
    current_user: AdminUser
):
    try:
        return user_service.create_new_user(
            data.email, 
            data.password, 
            data.full_name, 
            data.role
        )
    except Exception:
        raise HTTPException(status_code=400, detail=MESSAGES["U004"])
    
@router.put(
    "/{user_id}/role", 
    summary="Update user role",
    responses={
        404: {"description": MESSAGES["U002"]["detail"]},
        403: {"description": MESSAGES["U001"]["detail"]}
    }
)  
def change_role(
    user_id: str, 
    data: RoleUpdateRequest, 
    db: DbSession,
    current_user: AdminUser
):
    updated = user_service.update_user_role(db, user_id, data.new_role)
    if not updated:
        raise HTTPException(status_code=404, detail=MESSAGES["U002"])
    invalidate_profile_cache(user_id)
    return MESSAGES["S005"]

@router.post(
    "/assign-station", 
    summary="Assign station and audit type",
    responses={403: {"description": MESSAGES["U001"]["detail"]}}
)
def assign_location(
    data: StationAssignmentRequest,
    db: DbSession,
    current_user: AdminUser
):
    return user_service.assign_station(
        db, 
        data.user_id, 
        data.station_id, 
        data.audit_type_id
    )

@router.delete(
    "/remove-assignment", 
    summary="Remove station and audit type assignment from user",
    responses={
        404: {"description": MESSAGES["U003"]["detail"]},
        403: {"description": MESSAGES["U001"]["detail"]}
    }
)
def unassign_location(
    data: StationAssignmentRequest,
    db: DbSession,
    current_user: AdminUser
):
    user_service.remove_station_assignment(
        db, 
        data.user_id, 
        data.station_id, 
        data.audit_type_id
    )
    return MESSAGES["S002"]

@router.delete(
    "/delete/{user_id}", 
    summary="Permanently delete user",
    responses={403: {"description": MESSAGES["U001"]["detail"]}}
)
def remove_user(
    user_id: str,
    current_user: AdminUser
):
    user_service.delete_user(user_id)
    invalidate_profile_cache(user_id)
    return MESSAGES["S003"]

@router.post(
    "/login", 
    response_model=TokenResponse, 
    tags=["User Management"],
    responses={401: {"description": MESSAGES["U005"]["detail"]}}
)
async def login_user(credentials: UserLogin, db: DbSession):
    url = f"{SUPABASE_URL}/auth/v1/token?grant_type=password"
    headers = {"apikey": SUPABASE_ANON_KEY, "Content-Type": "application/json"}
    payload = {"email": credentials.email, "password": credentials.password}

    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=payload, headers=headers)
        
    if response.status_code != 200:
        raise HTTPException(status_code=401, detail=MESSAGES["U005"])
    data = response.json()
    user_id = data["user"]["id"]
    profile = await run_in_threadpool(
        lambda: db.query(Profile).filter(Profile.id == user_id).first()
    )
    if profile:
        cache_profile(profile.id, profile.role, profile.full_name)
    return {
        "access_token": data["access_token"],
        "token_type": "bearer",
        "user_id": user_id,
        "role": profile.role if profile else None,
        "full_name": profile.full_name if profile else None,
    }
