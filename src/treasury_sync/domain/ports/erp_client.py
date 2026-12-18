from dataclasses import dataclass
from typing import Protocol

from treasury_sync.domain.entities import PaymentOrder


@dataclass(frozen=True, slots=True)
class ERPSyncResult:
    success: bool
    attempts: int
    erp_reference_id: str | None = None
    error_message: str | None = None


class ERPClient(Protocol):
    async def sync_payment_order(self, order: PaymentOrder) -> ERPSyncResult: ...
