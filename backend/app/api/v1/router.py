from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    clinic,
    directory,
    hospital,
    notifications,
    organizations,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(clinic.router)
api_router.include_router(hospital.router)
api_router.include_router(directory.router)
api_router.include_router(notifications.router)
