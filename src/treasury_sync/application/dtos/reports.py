from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from treasury_sync.domain.value_objects import CountryCode, CurrencyCode, PaymentStatus


class CashflowItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    country_code: CountryCode
    company_id: UUID
    company_name: str
    currency: CurrencyCode
    status: PaymentStatus
    order_count: int
    total_amount: Decimal


class CashflowReportResponse(BaseModel):
    items: list[CashflowItemResponse]
    total_rows: int
