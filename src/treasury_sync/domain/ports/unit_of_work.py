from types import TracebackType
from typing import Protocol, Self

from treasury_sync.domain.ports.repositories import (
    AIRepository,
    AuditLogRepository,
    PaymentOrderRepository,
    ReportRepository,
    UserRepository,
    WebhookEventRepository,
)


class UnitOfWork(Protocol):
    users: UserRepository
    payment_orders: PaymentOrderRepository
    webhooks: WebhookEventRepository
    reports: ReportRepository
    ai: AIRepository
    audit_logs: AuditLogRepository

    async def __aenter__(self) -> Self: ...
    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None: ...
    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...
