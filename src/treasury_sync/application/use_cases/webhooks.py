from datetime import UTC, datetime
from uuid import uuid4

from treasury_sync.application.dtos.webhooks import ERPWebhookPayload, ERPWebhookResponse
from treasury_sync.domain.entities import AuditLog
from treasury_sync.domain.ports import PIIMasker, UnitOfWork
from treasury_sync.domain.value_objects import PaymentStatus


class ProcessERPWebhookUseCase:
    """Idempotent ERP webhook processor using PostgreSQL ON CONFLICT DO NOTHING."""

    def __init__(self, uow: UnitOfWork, pii_masker: PIIMasker) -> None:
        self._uow = uow
        self._pii_masker = pii_masker

    async def execute(self, payload: ERPWebhookPayload) -> ERPWebhookResponse:
        async with self._uow as uow:
            is_new = await uow.webhooks.insert_if_new(
                event_id=uuid4(),
                external_event_id=payload.external_event_id,
                event_type=payload.event_type,
                country_code=payload.country_code,
                company_id=payload.company_id,
                payment_order_id=payload.payment_order_id,
                payload=self._pii_masker.mask_dict(payload.model_dump(mode="json")),
            )
            if not is_new:
                await uow.commit()
                return ERPWebhookResponse(
                    status="duplicate_ignored",
                    external_event_id=payload.external_event_id,
                )

            if payload.event_type == "PAYMENT_CONFIRMED" and payload.payment_order_id is not None:
                order = await uow.payment_orders.get_by_id_for_webhook(
                    payload.payment_order_id,
                    payload.country_code,
                    payload.company_id,
                    for_update=True,
                )
                if order is not None and order.status == PaymentStatus.APPROVED:
                    order.mark_synced_erp(payload.erp_reference_id or payload.external_event_id)
                    await uow.payment_orders.update(order)

            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=payload.country_code,
                    company_id=payload.company_id,
                    actor_id=None,
                    action=f"WEBHOOK_{payload.event_type}",
                    resource_type="erp_webhook_event",
                    resource_id=payload.payment_order_id or uuid4(),
                    masked_changes={
                        "external_event_id": payload.external_event_id,
                        "event_type": payload.event_type,
                        "erp_reference_id": payload.erp_reference_id,
                    },
                    created_at=datetime.now(UTC),
                )
            )
            await uow.commit()

        return ERPWebhookResponse(
            status="processed",
            external_event_id=payload.external_event_id,
        )
