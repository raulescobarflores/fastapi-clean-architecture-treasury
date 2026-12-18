from datetime import UTC, datetime
from uuid import UUID, uuid4

from treasury_sync.application.dtos.payment_orders import (
    CreatePaymentOrderRequest,
    PaymentOrderResponse,
    RejectPaymentOrderRequest,
)
from treasury_sync.domain.entities import AuditLog, PaymentOrder
from treasury_sync.domain.exceptions import NotFoundError
from treasury_sync.domain.ports import PIIMasker, UnitOfWork
from treasury_sync.domain.value_objects import (
    CurrencyCode,
    Money,
    PaymentStatus,
    TenantScope,
)


class PaymentOrderUseCases:
    def __init__(self, uow: UnitOfWork, pii_masker: PIIMasker | None = None) -> None:
        self._uow = uow
        self._pii_masker = pii_masker

    async def create_order(
        self,
        request: CreatePaymentOrderRequest,
        scope: TenantScope,
    ) -> PaymentOrderResponse:
        now = datetime.now(UTC)
        initial_status = (
            PaymentStatus.PENDING_APPROVAL if request.submit_immediately else PaymentStatus.DRAFT
        )
        order = PaymentOrder(
            id=uuid4(),
            country_code=scope.country_code,
            company_id=scope.company_id,
            created_by=scope.user_id,
            beneficiary_name=request.beneficiary_name,
            beneficiary_tax_id=request.beneficiary_tax_id,
            beneficiary_bank_account=request.beneficiary_bank_account,
            money=Money(amount=request.amount, currency=request.currency),
            description=request.description,
            status=initial_status,
            created_at=now,
            updated_at=now,
        )

        async with self._uow as uow:
            created = await uow.payment_orders.create(order)
            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=created.country_code,
                    company_id=created.company_id,
                    actor_id=scope.user_id,
                    action="PAYMENT_ORDER_CREATED",
                    resource_type="payment_order",
                    resource_id=created.id,
                    masked_changes=(
                        self._pii_masker.mask_dict(
                            {
                                "beneficiary_name": created.beneficiary_name,
                                "beneficiary_tax_id": created.beneficiary_tax_id,
                                "beneficiary_bank_account": created.beneficiary_bank_account,
                                "amount": str(created.money.amount),
                                "currency": created.money.currency.value,
                                "status": created.status.value,
                            }
                        )
                        if self._pii_masker is not None
                        else {
                            "beneficiary_name": created.beneficiary_name,
                            "amount": str(created.money.amount),
                            "currency": created.money.currency.value,
                            "status": created.status.value,
                        }
                    ),
                    created_at=now,
                )
            )
            await uow.commit()

        return PaymentOrderResponse.from_entity(created)

    async def list_orders(
        self,
        scope: TenantScope,
        *,
        status: PaymentStatus | None = None,
        currency: CurrencyCode | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PaymentOrderResponse]:
        async with self._uow as uow:
            orders = await uow.payment_orders.list_orders(
                scope, status=status, currency=currency, limit=limit, offset=offset
            )
        return [PaymentOrderResponse.from_entity(o) for o in orders]

    async def get_order(self, order_id: UUID, scope: TenantScope) -> PaymentOrderResponse:
        async with self._uow as uow:
            order = await uow.payment_orders.get_by_id(order_id, scope)
            if order is None:
                raise NotFoundError("PaymentOrder", str(order_id))
        return PaymentOrderResponse.from_entity(order)

    async def submit_order(self, order_id: UUID, scope: TenantScope) -> PaymentOrderResponse:
        async with self._uow as uow:
            order = await uow.payment_orders.get_by_id(order_id, scope, for_update=True)
            if order is None:
                raise NotFoundError("PaymentOrder", str(order_id))
            previous = order.status.value
            order.submit()
            updated = await uow.payment_orders.update(order)
            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=updated.country_code,
                    company_id=updated.company_id,
                    actor_id=scope.user_id,
                    action="PAYMENT_ORDER_SUBMITTED",
                    resource_type="payment_order",
                    resource_id=updated.id,
                    masked_changes={"from_status": previous, "to_status": updated.status.value},
                    created_at=datetime.now(UTC),
                )
            )
            await uow.commit()
        return PaymentOrderResponse.from_entity(updated)

    async def approve_order(self, order_id: UUID, scope: TenantScope) -> PaymentOrder:
        """Approve inside a row-locked transaction (SELECT ... FOR UPDATE) to prevent duplicates."""
        async with self._uow as uow:
            order = await uow.payment_orders.get_by_id(order_id, scope, for_update=True)
            if order is None:
                raise NotFoundError("PaymentOrder", str(order_id))
            previous = order.status.value
            order.approve(scope.user_id)
            updated = await uow.payment_orders.update(order)
            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=updated.country_code,
                    company_id=updated.company_id,
                    actor_id=scope.user_id,
                    action="PAYMENT_ORDER_APPROVED",
                    resource_type="payment_order",
                    resource_id=updated.id,
                    masked_changes={"from_status": previous, "to_status": updated.status.value},
                    created_at=datetime.now(UTC),
                )
            )
            await uow.commit()
        return updated

    async def reject_order(
        self,
        order_id: UUID,
        request: RejectPaymentOrderRequest,
        scope: TenantScope,
    ) -> PaymentOrderResponse:
        async with self._uow as uow:
            order = await uow.payment_orders.get_by_id(order_id, scope, for_update=True)
            if order is None:
                raise NotFoundError("PaymentOrder", str(order_id))
            previous = order.status.value
            order.reject(request.reason)
            updated = await uow.payment_orders.update(order)
            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=updated.country_code,
                    company_id=updated.company_id,
                    actor_id=scope.user_id,
                    action="PAYMENT_ORDER_REJECTED",
                    resource_type="payment_order",
                    resource_id=updated.id,
                    masked_changes={
                        "from_status": previous,
                        "to_status": updated.status.value,
                        "reason": updated.rejection_reason,
                    },
                    created_at=datetime.now(UTC),
                )
            )
            await uow.commit()
        return PaymentOrderResponse.from_entity(updated)
