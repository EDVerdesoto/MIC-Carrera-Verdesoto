import os
import json
import time
from threading import Lock
from types import SimpleNamespace
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import Profile

supabase_jwk_env = os.getenv("SUPABASE_JWK")

try:
    SUPABASE_JWK = json.loads(supabase_jwk_env) if supabase_jwk_env else {}
except json.JSONDecodeError:
    SUPABASE_JWK = {}

ALGORITHM = "ES256"
security = HTTPBearer()
PROFILE_CACHE_TTL_SECONDS = int(os.getenv("AUTH_PROFILE_CACHE_SECONDS", "30"))
_profile_cache = {}
_profile_cache_lock = Lock()


def cache_profile(user_id, role, full_name=None):
    snapshot = SimpleNamespace(id=user_id, role=role, full_name=full_name)
    with _profile_cache_lock:
        _profile_cache[str(user_id)] = (
            time.monotonic() + PROFILE_CACHE_TTL_SECONDS,
            snapshot,
        )
    return snapshot


def invalidate_profile_cache(user_id):
    with _profile_cache_lock:
        _profile_cache.pop(str(user_id), None)


def _get_cached_profile(user_id):
    key = str(user_id)
    with _profile_cache_lock:
        cached = _profile_cache.get(key)
        if not cached:
            return None
        expires_at, snapshot = cached
        if expires_at <= time.monotonic():
            _profile_cache.pop(key, None)
            return None
        return snapshot

def get_current_user(
    db: Session = Depends(get_db), 
    auth: HTTPAuthorizationCredentials = Depends(security) 
):
    token = auth.credentials
    try:
        payload = jwt.decode(
            token, 
            SUPABASE_JWK, 
            algorithms=[ALGORITHM],
            audience="authenticated",
            options={
                "verify_aud": True,
                "verify_sub": True,
                "verify_iat": True,
                "verify_exp": True
            }
        )
        
        user_uuid: str = payload.get("sub")
        
        if not user_uuid:
            raise HTTPException(status_code=401, detail="UUID no encontrado en el token")
        cached_user = _get_cached_profile(user_uuid)
        if cached_user is not None:
            return cached_user
        user = db.query(Profile).filter(Profile.id == user_uuid).first()
        if user is None:
            raise HTTPException(
                status_code=404, 
                detail=f"Usuario {user_uuid} no registrado en la tabla profiles"
            )
            
        return user
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail=f"Error de validación JWT: {str(e)}"
        )


class RoleChecker:
    def __init__(self, allowed_roles: list):
        self.allowed_roles = allowed_roles

    def __call__(self, user: Profile = Depends(get_current_user)):
        if user.role not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acceso denegado. Se requiere uno de estos roles: {self.allowed_roles}"
            )
        return cache_profile(user.id, user.role, user.full_name)
