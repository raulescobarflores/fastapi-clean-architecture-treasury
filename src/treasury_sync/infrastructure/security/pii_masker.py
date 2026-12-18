import json
import logging
from typing import Any

SENSITIVE_KEY_FRAGMENTS = (
    "tax_id",
    "rut",
    "dni",
    "bank_account",
    "account_number",
    "iban",
    "password",
    "secret",
    "token",
)


def mask_sensitive_value(value: str) -> str:
    """Mask PII values (RUT/DNI, bank accounts) keeping only the last 4 visible characters."""
    cleaned = value.strip()
    if len(cleaned) <= 4:
        return "****"
    return f"{'*' * (len(cleaned) - 4)}{cleaned[-4:]}"


def mask_pii_dict(data: Any) -> Any:
    """Recursively mask sensitive fields in dicts/lists for Ley N° 21.719 compliance."""
    if isinstance(data, dict):
        masked: dict[str, Any] = {}
        for key, val in data.items():
            lower_key = key.lower()
            if isinstance(val, str) and any(frag in lower_key for frag in SENSITIVE_KEY_FRAGMENTS):
                masked[key] = mask_sensitive_value(val)
            else:
                masked[key] = mask_pii_dict(val)
        return masked
    if isinstance(data, list):
        return [mask_pii_dict(item) for item in data]
    return data


class PIISafeJsonFormatter(logging.Formatter):
    """Structured JSON log formatter that automatically masks PII fields."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload["context"] = mask_pii_dict(extra_data)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(PIISafeJsonFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
