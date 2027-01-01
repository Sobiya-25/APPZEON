
import os

from fastapi import Depends, FastAPI
from app.database import get_db
from fastapi.middleware.cors import CORSMiddleware

# Authentication and user management
from app.routes.auth import router as auth_router
from app.routes.admin import router as admin_router
from app.routes.admin_planner import router as admin_planner_router
from app.routes.business_operations import hr, finance

# Project and task management
from app.routes.projects import router as projects_router
from app.routes.tasks import router as tasks_router
from app.routes.attachments import router as attachments_router

# Collaboration and analytics
from app.routes.comments import router as comments_router
from app.routes.dashboard import router as dashboard_router
from app.routes.availability import router as availability_router
from app.routes.employee_profiles import router as employee_profiles_router
from app.routes.clients import router as clients_router
from app.routes.meetings import router as meetings_router
from app.routes.activity import router as activity_router
from app.routes.attendance import router as attendance_router
from app.routes.leave import router as leave_router
from app.routes.notifications import router as notifications_router
from app.routes.task_time import router as task_time_router
from app.routes.personal_todos import router as personal_todos_router
from app.routes.daily_reports import router as daily_reports_router


app = FastAPI(
    title="APPZEON Project Management API",
    description=(
        "Project and Team Management Platform "
        "with JWT Authentication, Role-Based Access Control, "
        "Project Management, Task Management, Comments, "
        "Activity History and Dashboard Analytics."
    ),
    version="1.0.0",
)


# Frontend connection
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip().rstrip("/")
        for origin in os.getenv(
            "TASKORA_CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000",
        ).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def prevent_private_response_caching(request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


# Register API routers
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(admin_planner_router)
app.include_router(hr)
app.include_router(finance)
app.include_router(projects_router)
app.include_router(tasks_router)
app.include_router(attachments_router)
app.include_router(comments_router)
app.include_router(dashboard_router)
app.include_router(availability_router)
app.include_router(employee_profiles_router)
app.include_router(clients_router)
app.include_router(meetings_router)
app.include_router(activity_router)
app.include_router(attendance_router)
app.include_router(leave_router)
app.include_router(notifications_router)
app.include_router(task_time_router)
app.include_router(personal_todos_router)
app.include_router(daily_reports_router)

# Root endpoint
@app.get("/", tags=["System"])
def home():
    return {
        "application": "APPZEON",
        "message": "APPZEON Backend is running!",
        "status": "success",
        "version": "1.0.0",
    }


# Health check endpoint
@app.get("/health", tags=["System"])
def health_check(db=Depends(get_db)):
    return {
        "application": "APPZEON",
        "status": "healthy",
    }
