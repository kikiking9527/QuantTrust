from fastapi import APIRouter

from .chain import chain_mode
from .config import get_settings
from .database import get_engine

health_router = APIRouter()
api_router = APIRouter()


@health_router.get("/health")
def health() -> dict:
    settings = get_settings()
    get_engine(settings)
    mode = chain_mode(settings)
    return {
        "status": "ok",
        "chain_adapter": settings.chain_adapter,
        "chain_mode": mode,
        "chain_available": mode == "mock",
    }


@api_router.get("/status")
def api_status() -> dict:
    settings = get_settings()
    mode = chain_mode(settings)
    return {
        "service": "QuantTrust",
        "api_version": "0.1",
        "chain_mode": mode,
        "chain_available": mode == "mock",
    }
