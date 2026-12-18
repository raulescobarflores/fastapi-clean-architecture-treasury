from types import TracebackType
from typing import Self

from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from treasury_sync.infrastructure.db.repositories.ai_repo import PostgresAIRepository
from treasury_sync.infrastructure.db.repositories.audit_repo import PostgresAuditLogRepository
from treasury_sync.infrastructure.db.repositories.payment_order_repo import (
    PostgresPaymentOrderRepository,
)
from treasury_sync.infrastructure.db.repositories.report_repo import PostgresReportRepository
from treasury_sync.infrastructure.db.repositories.user_repo import PostgresUserRepository
from treasury_sync.infrastructure.db.repositories.webhook_repo import (
    PostgresWebhookEventRepository,
)


class PostgresUnitOfWork:
    """Explicit async Unit of Work backed by a psycopg_pool connection."""

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool
        self._conn_cm = None
        self._conn: AsyncConnection | None = None

    async def __aenter__(self) -> Self:
        self._conn_cm = self._pool.connection()
        self._conn = await self._conn_cm.__aenter__()
        self.users = PostgresUserRepository(self._conn)
        self.payment_orders = PostgresPaymentOrderRepository(self._conn)
        self.webhooks = PostgresWebhookEventRepository(self._conn)
        self.reports = PostgresReportRepository(self._conn)
        self.ai = PostgresAIRepository(self._conn)
        self.audit_logs = PostgresAuditLogRepository(self._conn)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if self._conn is not None and exc_type is not None:
            await self._conn.rollback()
        if self._conn_cm is not None:
            await self._conn_cm.__aexit__(exc_type, exc_val, exc_tb)
        self._conn = None
        self._conn_cm = None

    async def commit(self) -> None:
        if self._conn is not None:
            await self._conn.commit()

    async def rollback(self) -> None:
        if self._conn is not None:
            await self._conn.rollback()
