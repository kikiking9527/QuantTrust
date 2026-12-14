from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import get_settings
from .database import init_db
from .routes import api_router, health_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db(get_settings())
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="QuantTrust", version="0.1.0", lifespan=lifespan)
    app.include_router(health_router)
    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
