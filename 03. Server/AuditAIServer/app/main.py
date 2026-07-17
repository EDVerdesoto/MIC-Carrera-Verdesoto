import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.routers import users, audits, catalogs
from app.services.automatic_audit_scheduler import automatic_audit_scheduler

tags_metadata = [
    {
        "name": "Main Audit Workflow",
        "description": "Automated audit processes for specific hours and full-day parallel execution.",
    },
    {
        "name": "User Management",
        "description": "Operations to manage auditors, roles, and station assignments.",
    },
    {
        "name": "Catalog",
        "description": "Operations to list all available stations, audit types, and schedules.",
    },
    {
        "name": "Component Testing (Sandbox)",
        "description": "Technical endpoints to validate YOLO models, video capture, and color analysis in isolation.",
    },
]

APP_ENV = os.getenv("APP_ENV", "development")

app = FastAPI(
    title="AuditAI System API",
    description="Automated AI-driven quality audit system for food assembly lines.",
    version="1.0.0",
    openapi_tags=tags_metadata
)

allowed_origins = [
    "http://localhost:5173",      # Vite dev server
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

# ── Routers ───────────────────────────────────────────────────────
app.include_router(audits.router, prefix="/audit", tags=["Main Audit Workflow"])
app.include_router(users.router, prefix="/users", tags=["User Management"])
app.include_router(catalogs.router, prefix="/catalog", tags=["Catalog"])

# Test/Sandbox endpoints only available outside production
if APP_ENV != "production":
    from app.api.routers import tests
    app.include_router(tests.router, prefix="/test", tags=["Component Testing (Sandbox)"])

@app.get("/")
def read_root():
    return {"mensaje": "Server is running correctly"}

@app.on_event("startup")
async def start_automatic_audits():
    automatic_audit_scheduler.start()

@app.on_event("shutdown")
async def stop_automatic_audits():
    await automatic_audit_scheduler.stop()

# uvicorn uvicorn app.main:app --reload    desde la carpeta AuditAIServer
# http://127.0.0.1:8000/docs               para ver la documentación
