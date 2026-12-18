from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from treasury_sync.domain.exceptions import ConflictError, ValidationError
from treasury_sync.domain.value_objects import (
    ALLOWED_TRANSITIONS,
    CountryCode,
    Money,
    PaymentStatus,
)


@dataclass(slots=True)
class PaymentOrder:
    id: UUID
    country_code: CountryCode
    company_id: UUID
    created_by: UUID
    beneficiary_name: str
    beneficiary_tax_id: str
    beneficiary_bank_account: str
    money: Money
    description: str
    status: PaymentStatus
    created_at: datetime
    updated_at: datetime
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    erp_reference_id: str | None = None
    erp_sync_attempts: int = 0
    erp_last_error: str | None = None

    def _assert_transition(self, target: PaymentStatus) -> None:
        if target not in ALLOWED_TRANSITIONS[self.status]:
            raise ConflictError(
                f"Invalid payment order transition: {self.status.value} -> {target.value}"
            )

    def submit(self) -> None:
        self._assert_transition(PaymentStatus.PENDING_APPROVAL)
        self.status = PaymentStatus.PENDING_APPROVAL
        self.updated_at = datetime.now(UTC)

    def approve(self, approver_id: UUID) -> None:
        self._assert_transition(PaymentStatus.APPROVED)
        now = datetime.now(UTC)
        self.status = PaymentStatus.APPROVED
        self.approved_by = approver_id
        self.approved_at = now
        self.updated_at = now

    def reject(self, reason: str) -> None:
        cleaned = reason.strip()
        if not cleaned:
            raise ValidationError("Rejection reason is required")
        self._assert_transition(PaymentStatus.REJECTED)
        self.status = PaymentStatus.REJECTED
        self.rejection_reason = cleaned
        self.updated_at = datetime.now(UTC)

    def mark_synced_erp(self, erp_reference_id: str) -> None:
        self._assert_transition(PaymentStatus.SYNCED_ERP)
        self.status = PaymentStatus.SYNCED_ERP
        self.erp_reference_id = erp_reference_id
        self.erp_last_error = None
        self.updated_at = datetime.now(UTC)
