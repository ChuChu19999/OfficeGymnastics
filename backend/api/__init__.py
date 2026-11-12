from fastapi import APIRouter
from api.auth import router as auth_router
from api.employees import router as employees_router
from api.notifications import router_v1
from api.user import router as user_router

api_router = APIRouter(prefix="/api")
api_router.include_router(auth_router, prefix="/v1")
api_router.include_router(employees_router, prefix="/v1")
api_router.include_router(router_v1)
api_router.include_router(user_router, prefix="/v1")
