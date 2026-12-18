from fastapi import APIRouter, Depends, Header, Request

from treasury_sync.application.dtos.webhooks import ERPWebhookPayload, ERPWebhookResponse
from treasury_sync.application.use_cases.webhooks import ProcessERPWebhookUseCase
from treasury_sync.config import Settings, get_settings
from treasury_sync.domain.exceptions import AuthenticationError
from treasury_sync.domain.ports import PIIMasker, UnitOfWork
from treasury_sync.infrastructure.security.hmac import verify_hmac_signature
from treasury_sync.presentation.dependencies import get_pii_masker, get_uow

router = APIRouter(prefix="/api/v1/webhooks", tags=["ERP Webhooks"])


@router.post(
    "/erp",
    response_model=ERPWebhookResponse,
    summary="Receive HMAC-signed, idempotent ERP payment/collection webhooks",
)
async def receive_erp_webhook(
    request: Request,
    x_erp_signature: str = Header(default="", alias="X-ERP-Signature"),
    uow: UnitOfWork = Depends(get_uow),
    pii_masker: PIIMasker = Depends(get_pii_masker),
    settings: Settings = Depends(get_settings),
) -> ERPWebhookResponse:
    raw_body = await request.body()
    if not verify_hmac_signature(raw_body, x_erp_signature, settings.erp_webhook_secret):
        raise AuthenticationError("Invalid ERP webhook HMAC signature")

    payload = ERPWebhookPayload.model_validate_json(raw_body)
    return await ProcessERPWebhookUseCase(uow, pii_masker=pii_masker).execute(payload)
