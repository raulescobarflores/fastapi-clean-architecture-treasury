from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI

from treasury_sync.config import Settings, get_settings
from treasury_sync.domain.ports import AIProvider, ERPClient, UnitOfWork
from treasury_sync.infrastructure.ai.mock_adapter import MockAIProvider
from treasury_sync.infrastructure.ai.openai_adapter import OpenAIAdapter
from treasury_sync.infrastructure.db.pool import create_db_pool
from treasury_sync.infrastructure.integrations.erp_http_client import ResilientERPClient
from treasury_sync.infrastructure.security.pii_masker import configure_logging
from treasury_sync.presentation.exception_handlers import register_exception_handlers
from treasury_sync.presentation.routers import (
    ai,
    audit,
    auth,
    health,
    payment_orders,
    reports,
    webhooks,
)


def _build_erp_client(settings: Settings) -> ERPClient:
    return ResilientERPClient(
        mode=settings.erp_mode,
        base_url=settings.erp_base_url,
        api_key=settings.erp_api_key,
        timeout_seconds=settings.erp_timeout_seconds,
        max_retries=settings.erp_max_retries,
        backoff_base_seconds=settings.erp_backoff_base_seconds,
    )


def _build_ai_provider(settings: Settings) -> AIProvider:
    if settings.ai_mode == "openai":
        return OpenAIAdapter(
            api_key=settings.ai_api_key,
            base_url=settings.ai_base_url,
            model=settings.ai_model,
            timeout_seconds=settings.ai_timeout_seconds,
        )
    return MockAIProvider()


def create_app(
    *,
    settings: Settings | None = None,
    uow_factory: Callable[[], UnitOfWork] | None = None,
    erp_client: ERPClient | None = None,
    ai_provider: AIProvider | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.erp_client = erp_client or _build_erp_client(cfg)
        app.state.ai_provider = ai_provider or _build_ai_provider(cfg)

        if uow_factory is not None:
            app.state.uow_factory = uow_factory
            app.state.db_pool = None
            yield
            return

        pool = create_db_pool(cfg)
        await pool.open()
        app.state.db_pool = pool
        try:
            yield
        finally:
            await pool.close()

    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        description=(
            "Multi-country treasury, reconciliation, and ERP integration hub "
            "(Chile, Perú, Colombia, México) built with Clean Architecture, "
            "FastAPI, Pydantic v2, and raw parameterized PostgreSQL 16 SQL."
        ),
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    if settings is not None:
        app.dependency_overrides[get_settings] = lambda: cfg

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(payment_orders.router)
    app.include_router(webhooks.router)
    app.include_router(reports.router)
    app.include_router(ai.router)
    app.include_router(audit.router)

    return app


app = create_app()
