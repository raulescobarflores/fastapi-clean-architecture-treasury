from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest

from treasury_sync.domain.entities import PaymentOrder
from treasury_sync.domain.exceptions import ConflictError, ValidationError
from treasury_sync.domain.value_objects import CountryCode, CurrencyCode, Money, PaymentStatus


def _make_order(status: PaymentStatus = PaymentStatus.DRAFT) -> PaymentOrder:
    now = datetime.now(UTC)
    return PaymentOrder(
        id=uuid4(),
        country_code=CountryCode.CL,
        company_id=uuid4(),
        created_by=uuid4(),
        beneficiary_name="Proveedor Sur SpA",
        beneficiary_tax_id="76.123.456-7",
        beneficiary_bank_account="001234567890",
        money=Money(amount=Decimal("250000.00"), currency=CurrencyCode.CLP),
        description="Factura 101",
        status=status,
        created_at=now,
        updated_at=now,
    )


def test_money_rejects_non_positive_and_excess_decimals() -> None:
    with pytest.raises(ValidationError):
        Money(amount=Decimal("0"), currency=CurrencyCode.CLP)

    with pytest.raises(ValidationError):
        Money(amount=Decimal("10.123"), currency=CurrencyCode.USD)


def test_payment_order_valid_lifecycle() -> None:
    order = _make_order(PaymentStatus.DRAFT)
    order.submit()
    assert order.status == PaymentStatus.PENDING_APPROVAL

    approver_id = uuid4()
    order.approve(approver_id)
    assert order.status == PaymentStatus.APPROVED
    assert order.approved_by == approver_id

    order.mark_synced_erp("ERP-CL-001")
    assert order.status == PaymentStatus.SYNCED_ERP
    assert order.erp_reference_id == "ERP-CL-001"


def test_payment_order_prevents_double_approval() -> None:
    order = _make_order(PaymentStatus.PENDING_APPROVAL)
    order.approve(uuid4())
    with pytest.raises(ConflictError):
        order.approve(uuid4())
