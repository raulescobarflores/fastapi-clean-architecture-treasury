import hashlib
import hmac


def compute_hmac_signature(payload: bytes, secret: str) -> str:
    """Compute hex-encoded HMAC-SHA256 digest for ERP webhook payloads."""
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


def verify_hmac_signature(payload: bytes, signature: str, secret: str) -> bool:
    """Constant-time verification of X-ERP-Signature header."""
    if not signature:
        return False
    cleaned = signature.removeprefix("sha256=").strip()
    expected = compute_hmac_signature(payload, secret)
    return hmac.compare_digest(cleaned, expected)
