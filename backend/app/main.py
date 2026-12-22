"""FastAPI application factory + lifespan startup."""

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .auth import require_token
from .config import get_cors_origins
from .database import init_db
from .routers import (
    categories,
    chat,
    health,
    receipt,
    settings,
    summary,
    transactions,
    wallets,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="DompetAI Backend", version="0.1.0", lifespan=lifespan)

    origins = get_cors_origins()
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=("*" not in origins),
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # Public (tanpa token)
    app.include_router(health.router, prefix="/api")

    # Terproteksi oleh require_token jika APP_ACCESS_TOKEN diisi
    app.include_router(
        wallets.router, prefix="/api/wallets", dependencies=[Depends(require_token)]
    )
    app.include_router(
        categories.router,
        prefix="/api/categories",
        dependencies=[Depends(require_token)],
    )
    app.include_router(
        transactions.router,
        prefix="/api/transactions",
        dependencies=[Depends(require_token)],
    )
    app.include_router(
        summary.router, prefix="/api/summary", dependencies=[Depends(require_token)]
    )
    app.include_router(
        chat.router, prefix="/api/chat", dependencies=[Depends(require_token)]
    )
    app.include_router(
        receipt.router, prefix="/api/receipt", dependencies=[Depends(require_token)]
    )
    app.include_router(
        settings.router, prefix="/api/settings", dependencies=[Depends(require_token)]
    )

    return app


app = create_app()
