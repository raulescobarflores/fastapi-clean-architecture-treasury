import asyncio
import logging
from uuid import uuid4

import httpx

from treasury_sync.domain.entities import PaymentOrder
from treasury_sync.domain.ports import ERPSyncResult

logger = logging.getLogger(__name__)


class ResilientERPClient:
    """Async HTTP ERP client with explicit timeouts, exponential backoff, and sandbox mode."""

    def __init__(
        self,
        *,
        mode: str = "sandbox",
        base_url: str = "https://sandbox-erp.example.com/api/v1",
        api_key: str = "sandbox-api-key",
        timeout_seconds: float = 5.0,
        max_retries: int = 3,
        backoff_base_seconds: float = 0.25,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._mode = mode
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._timeout = httpx.Timeout(timeout_seconds)
        self._max_retries = max(1, max_retries)
        self._backoff_base = backoff_base_seconds
        self._http_client = http_client

    async def sync_payment_order(self, order: PaymentOrder) -> ERPSyncResult:
        if self._mode == "sandbox":
            ref_id = f"ERP-{order.country_code.value}-{uuid4().hex[:10].upper()}"
            logger.info(
                "ERP sandbox sync completed",
                extra={
                    "extra_data": {
                        "payment_order_id": str(order.id),
                        "country_code": order.country_code.value,
                        "erp_reference_id": ref_id,
                    }
                },
            )
            return ERPSyncResult(success=True, attempts=1, erp_reference_id=ref_id)

        payload = {
            "external_id": str(order.id),
            "country_code": order.country_code.value,
            "company_id": str(order.company_id),
            "beneficiary_name": order.beneficiary_name,
            "beneficiary_tax_id": order.beneficiary_tax_id,
            "beneficiary_bank_account": order.beneficiary_bank_account,
            "amount": str(order.money.amount),
            "currency": order.money.currency.value,
            "description": order.description,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Idempotency-Key": str(order.id),
            "Content-Type": "application/json",
        }

        last_error = "Unknown ERP error"
        owns_client = self._http_client is None
        client = self._http_client or httpx.AsyncClient(timeout=self._timeout)

        try:
            for attempt in range(1, self._max_retries + 1):
                try:
                    response = await client.post(
                        f"{self._base_url}/payment-orders",
                        json=payload,
                        headers=headers,
                        timeout=self._timeout,
                    )
                    if 200 <= response.status_code < 300:
                        data = response.json()
                        ref = str(data.get("erp_reference_id") or f"ERP-{order.id.hex[:10]}")
                        return ERPSyncResult(success=True, attempts=attempt, erp_reference_id=ref)
                    if 400 <= response.status_code < 500 and response.status_code != 429:
                        return ERPSyncResult(
                            success=False,
                            attempts=attempt,
                            error_message=f"ERP rejected request ({response.status_code})",
                        )
                    last_error = f"ERP transient status {response.status_code}"
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = f"ERP transport error: {exc.__class__.__name__}"

                if attempt < self._max_retries:
                    await asyncio.sleep(self._backoff_base * (2 ** (attempt - 1)))
        finally:
            if owns_client:
                await client.aclose()

        return ERPSyncResult(success=False, attempts=self._max_retries, error_message=last_error)
