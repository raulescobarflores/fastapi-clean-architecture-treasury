from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol
from uuid import UUID

from treasury_sync.domain.entities import (
    AIActionProposal,
    AIAnalysisRun,
    AuditLog,
    PaymentOrder,
    User,
)
from treasury_sync.domain.value_objects import CountryCode, CurrencyCode, PaymentStatus, TenantScope


@dataclass(frozen=True, slots=True)
class CashflowRow:
    country_code: CountryCode
    company_id: UUID
    company_name: str
    currency: CurrencyCode
    status: PaymentStatus
    order_count: int
    total_amount: Decimal


class UserRepository(Protocol):
    async def get_by_email(self, email: str) -> User | None: ...
    async def get_by_id(self, user_id: UUID) -> User | None: ...


class PaymentOrderRepository(Protocol):
    async def create(self, order: PaymentOrder) -> PaymentOrder: ...
    async def get_by_id(
        self,
        order_id: UUID,
        scope: TenantScope,
        *,
        for_update: bool = False,
    ) -> PaymentOrder | None: ...
    async def get_by_id_for_webhook(
        self,
        order_id: UUID,
        country_code: CountryCode,
        company_id: UUID,
        *,
        for_update: bool = False,
    ) -> PaymentOrder | None: ...
    async def list_orders(
        self,
        scope: TenantScope,
        *,
        status: PaymentStatus | None = None,
        currency: CurrencyCode | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PaymentOrder]: ...
    async def update(self, order: PaymentOrder) -> PaymentOrder: ...
    async def record_erp_sync_result(
        self,
        order_id: UUID,
        *,
        attempts: int,
        erp_reference_id: str | None,
        last_error: str | None,
        mark_synced: bool,
    ) -> None: ...


class WebhookEventRepository(Protocol):
    async def insert_if_new(
        self,
        *,
        event_id: UUID,
        external_event_id: str,
        event_type: str,
        country_code: CountryCode,
        company_id: UUID,
        payment_order_id: UUID | None,
        payload: dict[str, Any],
    ) -> bool: ...


class ReportRepository(Protocol):
    async def get_cashflow(
        self,
        scope: TenantScope,
        *,
        country_code: CountryCode | None = None,
        currency: CurrencyCode | None = None,
    ) -> list[CashflowRow]: ...


class AIRepository(Protocol):
    async def create_run(self, run: AIAnalysisRun) -> AIAnalysisRun: ...
    async def create_proposals(
        self, proposals: list[AIActionProposal]
    ) -> list[AIActionProposal]: ...
    async def get_proposal(
        self,
        proposal_id: UUID,
        scope: TenantScope,
        *,
        for_update: bool = False,
    ) -> AIActionProposal | None: ...
    async def update_proposal(self, proposal: AIActionProposal) -> AIActionProposal: ...


class AuditLogRepository(Protocol):
    async def create(self, log: AuditLog) -> AuditLog: ...
    async def list_logs(
        self,
        scope: TenantScope,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditLog]: ...
