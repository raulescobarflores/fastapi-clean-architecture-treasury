from enum import StrEnum


class PaymentStatus(StrEnum):
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SYNCED_ERP = "SYNCED_ERP"


ALLOWED_TRANSITIONS: dict[PaymentStatus, frozenset[PaymentStatus]] = {
    PaymentStatus.DRAFT: frozenset({PaymentStatus.PENDING_APPROVAL}),
    PaymentStatus.PENDING_APPROVAL: frozenset({PaymentStatus.APPROVED, PaymentStatus.REJECTED}),
    PaymentStatus.APPROVED: frozenset({PaymentStatus.SYNCED_ERP}),
    PaymentStatus.REJECTED: frozenset(),
    PaymentStatus.SYNCED_ERP: frozenset(),
}
