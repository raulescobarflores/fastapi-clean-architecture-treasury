from treasury_sync.infrastructure.security.hmac import (
    compute_hmac_signature,
    verify_hmac_signature,
)
from treasury_sync.infrastructure.security.pii_masker import (
    mask_pii_dict,
    mask_sensitive_value,
)


def test_mask_sensitive_value_and_dict() -> None:
    assert mask_sensitive_value("76.123.456-7") == "********56-7"
    assert mask_sensitive_value("1234") == "****"

    masked = mask_pii_dict(
        {
            "beneficiary_name": "Acme SpA",
            "beneficiary_tax_id": "76.123.456-7",
            "beneficiary_bank_account": "001234567890",
            "amount": "1000.00",
        }
    )
    assert masked["beneficiary_name"] == "Acme SpA"
    assert masked["beneficiary_tax_id"] == "********56-7"
    assert masked["beneficiary_bank_account"] == "********7890"


def test_hmac_signature_roundtrip() -> None:
    payload = b'{"external_event_id":"evt-1"}'
    secret = "super-secret-webhook-key"
    sig = compute_hmac_signature(payload, secret)
    assert verify_hmac_signature(payload, sig, secret) is True
    assert verify_hmac_signature(payload, f"sha256={sig}", secret) is True
    assert verify_hmac_signature(payload, "invalid-sig", secret) is False
