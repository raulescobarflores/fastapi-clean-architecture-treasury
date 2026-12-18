from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from treasury_sync.domain.entities import PaymentOrder
from treasury_sync.domain.value_objects import CountryCode, CurrencyCode, PaymentStatus
from treasury_sync.infrastructure.security.pii_masker import mask_sensitive_value


class CreatePaymentOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    beneficiary_name: str = Field(min_length=2, max_length=150)
    beneficiary_tax_id: str = Field(min_length=4, max_length=32)
    beneficiary_bank_account: str = Field(min_length=4, max_length=64)
    amount: Decimal = Field(gt=Decimal("0"))
    currency: CurrencyCode
    description: str = Field(default="", max_length=500)
    submit_immediately: bool = False

    @field_validator("beneficiary_name", "beneficiary_tax_id", "beneficiary_bank_account")
    @classmethod
    def strip_required_fields(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @model_validator(mode="after")
    def validate_amount_precision(self) -> "CreatePaymentOrderRequest":
        if self.amount.as_tuple().exponent < -2:
            raise ValueError("Amount cannot have more than 2 decimal places")
        return self


class RejectPaymentOrderRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=5, max_length=500)

    @field_validator("reason")
    @classmethod
    def strip_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 5:
            raise ValueError("Rejection reason must be at least 5 characters")
        return cleaned


class PaymentOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    country_code: CountryCode
    company_id: UUID
    created_by: UUID
    approved_by: UUID | None
    beneficiary_name: str
    beneficiary_tax_id_masked: str
    beneficiary_bank_account_masked: str
    amount: Decimal
    currency: CurrencyCode
    description: str
    status: PaymentStatus
    rejection_reason: str | None
    erp_reference_id: str | None
    erp_sync_attempts: int
    erp_last_error: str | None
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None

    @classmethod
    def from_entity(cls, order: PaymentOrder) -> "PaymentOrderResponse":
        return cls(
            id=order.id,
            country_code=order.country_code,
            company_id=order.company_id,
            created_by=order.created_by,
            approved_by=order.approved_by,
            beneficiary_name=order.beneficiary_name,
            beneficiary_tax_id_masked=mask_sensitive_value(order.beneficiary_tax_id),
            beneficiary_bank_account_masked=mask_sensitive_value(order.beneficiary_bank_account),
            amount=order.money.amount,
            currency=order.money.currency,
            description=order.description,
            status=order.status,
            rejection_reason=order.rejection_reason,
            erp_reference_id=order.erp_reference_id,
            erp_sync_attempts=order.erp_sync_attempts,
            erp_last_error=order.erp_last_error,
            created_at=order.created_at,
            updated_at=order.updated_at,
            approved_at=order.approved_at,
        )
