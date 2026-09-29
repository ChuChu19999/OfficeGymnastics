from fastapi import APIRouter
from api.notifications import router_v1

api_router = APIRouter(prefix="/api")
api_router.include_router(router_v1)
