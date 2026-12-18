import logging
from datetime import UTC, datetime
from uuid import uuid4

from treasury_sync.domain.entities import AuditLog, PaymentOrder
from treasury_sync.domain.ports import ERPClient, UnitOfWork

logger = logging.getLogger(__name__)


class SyncPaymentOrderToERPUseCase:
    """Asynchronous post-approval ERP synchronization with attempt/error tracking."""

    def __init__(self, uow: UnitOfWork, erp_client: ERPClient) -> None:
        self._uow = uow
        self._erp_client = erp_client

    async def execute(self, order: PaymentOrder) -> None:
        result = await self._erp_client.sync_payment_order(order)
        async with self._uow as uow:
            await uow.payment_orders.record_erp_sync_result(
                order.id,
                attempts=result.attempts,
                erp_reference_id=result.erp_reference_id,
                last_error=result.error_message,
                mark_synced=result.success,
            )
            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=order.country_code,
                    company_id=order.company_id,
                    actor_id=None,
                    action="ERP_SYNC_SUCCEEDED" if result.success else "ERP_SYNC_FAILED",
                    resource_type="payment_order",
                    resource_id=order.id,
                    masked_changes={
                        "attempts": result.attempts,
                        "erp_reference_id": result.erp_reference_id,
                        "error": result.error_message,
                    },
                    created_at=datetime.now(UTC),
                )
            )
            await uow.commit()

        logger.info(
            "ERP sync finished",
            extra={
                "extra_data": {
                    "payment_order_id": str(order.id),
                    "success": result.success,
                    "attempts": result.attempts,
                }
            },
        )
