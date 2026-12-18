from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from treasury_sync.domain.value_objects import CountryCode


class ERPWebhookPayload(BaseModel):
    model_config = ConfigDict(extra="allow")

    external_event_id: str = Field(min_length=4, max_length=128)
    event_type: Literal["PAYMENT_CONFIRMED", "COLLECTION_RECEIVED"]
    country_code: CountryCode
    company_id: UUID
    payment_order_id: UUID | None = None
    erp_reference_id: str | None = None


class ERPWebhookResponse(BaseModel):
    status: Literal["processed", "duplicate_ignored"]
    external_event_id: str
