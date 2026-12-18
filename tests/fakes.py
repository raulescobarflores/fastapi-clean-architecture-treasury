from collections import defaultdict
from decimal import Decimal
from types import TracebackType
from typing import Any, Self
from uuid import UUID

from treasury_sync.domain.entities import (
    AIActionProposal,
    AIAnalysisRun,
    AuditLog,
    Company,
    PaymentOrder,
    User,
)
from treasury_sync.domain.ports import CashflowRow, ERPSyncResult
from treasury_sync.domain.value_objects import (
    CountryCode,
    CurrencyCode,
    PaymentStatus,
    TenantScope,
)


class InMemoryStore:
    def __init__(self) -> None:
        self.companies: dict[UUID, Company] = {}
        self.users: dict[UUID, User] = {}
        self.payment_orders: dict[UUID, PaymentOrder] = {}
        self.webhook_events: dict[str, dict[str, Any]] = {}
        self.ai_runs: dict[UUID, AIAnalysisRun] = {}
        self.ai_proposals: dict[UUID, AIActionProposal] = {}
        self.audit_logs: list[AuditLog] = []


class InMemoryUserRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    async def get_by_email(self, email: str) -> User | None:
        for user in self._store.users.values():
            if user.email.lower() == email.lower():
                return user
        return None

    async def get_by_id(self, user_id: UUID) -> User | None:
        return self._store.users.get(user_id)


class InMemoryPaymentOrderRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    async def create(self, order: PaymentOrder) -> PaymentOrder:
        self._store.payment_orders[order.id] = order
        return order

    async def get_by_id(
        self,
        order_id: UUID,
        scope: TenantScope,
        *,
        for_update: bool = False,
    ) -> PaymentOrder | None:
        order = self._store.payment_orders.get(order_id)
        if order is None:
            return None
        if not scope.is_regional and (
            order.country_code != scope.country_code or order.company_id != scope.company_id
        ):
            return None
        return order

    async def get_by_id_for_webhook(
        self,
        order_id: UUID,
        country_code: CountryCode,
        company_id: UUID,
        *,
        for_update: bool = False,
    ) -> PaymentOrder | None:
        order = self._store.payment_orders.get(order_id)
        if order is None:
            return None
        if order.country_code != country_code or order.company_id != company_id:
            return None
        return order

    async def list_orders(
        self,
        scope: TenantScope,
        *,
        status: PaymentStatus | None = None,
        currency: CurrencyCode | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PaymentOrder]:
        result: list[PaymentOrder] = []
        for order in self._store.payment_orders.values():
            if not scope.is_regional and (
                order.country_code != scope.country_code or order.company_id != scope.company_id
            ):
                continue
            if status is not None and order.status != status:
                continue
            if currency is not None and order.money.currency != currency:
                continue
            result.append(order)
        result.sort(key=lambda o: o.created_at, reverse=True)
        return result[offset : offset + limit]

    async def update(self, order: PaymentOrder) -> PaymentOrder:
        self._store.payment_orders[order.id] = order
        return order

    async def record_erp_sync_result(
        self,
        order_id: UUID,
        *,
        attempts: int,
        erp_reference_id: str | None,
        last_error: str | None,
        mark_synced: bool,
    ) -> None:
        order = self._store.payment_orders.get(order_id)
        if order is None:
            return
        order.erp_sync_attempts += attempts
        if mark_synced and order.status == PaymentStatus.APPROVED:
            order.status = PaymentStatus.SYNCED_ERP
            order.erp_reference_id = erp_reference_id
            order.erp_last_error = None
        else:
            order.erp_last_error = last_error


class InMemoryWebhookRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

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
    ) -> bool:
        if external_event_id in self._store.webhook_events:
            return False
        self._store.webhook_events[external_event_id] = {
            "id": event_id,
            "event_type": event_type,
            "country_code": country_code,
            "company_id": company_id,
            "payment_order_id": payment_order_id,
            "payload": payload,
        }
        return True


class InMemoryReportRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    async def get_cashflow(
        self,
        scope: TenantScope,
        *,
        country_code: CountryCode | None = None,
        currency: CurrencyCode | None = None,
    ) -> list[CashflowRow]:
        grouped: dict[tuple[CountryCode, UUID, CurrencyCode, PaymentStatus], list[Decimal]] = (
            defaultdict(list)
        )
        for order in self._store.payment_orders.values():
            if not scope.is_regional and (
                order.country_code != scope.country_code or order.company_id != scope.company_id
            ):
                continue
            if (
                scope.is_regional
                and country_code is not None
                and order.country_code != country_code
            ):
                continue
            if currency is not None and order.money.currency != currency:
                continue
            key = (order.country_code, order.company_id, order.money.currency, order.status)
            grouped[key].append(order.money.amount)

        rows: list[CashflowRow] = []
        for (cc, cid, curr, st), amounts in grouped.items():
            company = self._store.companies.get(cid)
            rows.append(
                CashflowRow(
                    country_code=cc,
                    company_id=cid,
                    company_name=company.legal_name if company else str(cid),
                    currency=curr,
                    status=st,
                    order_count=len(amounts),
                    total_amount=sum(amounts, Decimal("0.00")),
                )
            )
        return rows


class InMemoryAIRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    async def create_run(self, run: AIAnalysisRun) -> AIAnalysisRun:
        self._store.ai_runs[run.id] = run
        return run

    async def create_proposals(self, proposals: list[AIActionProposal]) -> list[AIActionProposal]:
        for p in proposals:
            self._store.ai_proposals[p.id] = p
        return proposals

    async def get_proposal(
        self,
        proposal_id: UUID,
        scope: TenantScope,
        *,
        for_update: bool = False,
    ) -> AIActionProposal | None:
        proposal = self._store.ai_proposals.get(proposal_id)
        if proposal is None:
            return None
        if not scope.is_regional and (
            proposal.country_code != scope.country_code or proposal.company_id != scope.company_id
        ):
            return None
        return proposal

    async def update_proposal(self, proposal: AIActionProposal) -> AIActionProposal:
        self._store.ai_proposals[proposal.id] = proposal
        return proposal


class InMemoryAuditRepo:
    def __init__(self, store: InMemoryStore) -> None:
        self._store = store

    async def create(self, log: AuditLog) -> AuditLog:
        self._store.audit_logs.append(log)
        return log

    async def list_logs(
        self,
        scope: TenantScope,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditLog]:
        filtered = [
            log
            for log in self._store.audit_logs
            if scope.is_regional
            or (log.country_code == scope.country_code and log.company_id == scope.company_id)
        ]
        filtered.sort(key=lambda item: item.created_at, reverse=True)
        return filtered[offset : offset + limit]


class InMemoryUnitOfWork:
    def __init__(self, store: InMemoryStore) -> None:
        self.users = InMemoryUserRepo(store)
        self.payment_orders = InMemoryPaymentOrderRepo(store)
        self.webhooks = InMemoryWebhookRepo(store)
        self.reports = InMemoryReportRepo(store)
        self.ai = InMemoryAIRepo(store)
        self.audit_logs = InMemoryAuditRepo(store)
        self.committed = False

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            await self.rollback()

    async def commit(self) -> None:
        self.committed = True

    async def rollback(self) -> None:
        self.committed = False


class FakeERPClient:
    async def sync_payment_order(self, order: PaymentOrder) -> ERPSyncResult:
        return ERPSyncResult(
            success=True,
            attempts=1,
            erp_reference_id=f"ERP-TEST-{order.id.hex[:8].upper()}",
        )
