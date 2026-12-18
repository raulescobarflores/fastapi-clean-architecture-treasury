from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt

from treasury_sync.domain.exceptions import AuthenticationError
from treasury_sync.domain.value_objects import CountryCode, TenantScope, UserRole


def create_access_token(
    *,
    user_id: UUID,
    role: UserRole,
    country_code: CountryCode,
    company_id: UUID,
    secret_key: str,
    algorithm: str = "HS256",
    expire_minutes: int = 60,
) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role.value,
        "country_code": country_code.value,
        "company_id": str(company_id),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expire_minutes)).timestamp()),
    }
    return jwt.encode(payload, secret_key, algorithm=algorithm)


def decode_access_token(
    token: str,
    *,
    secret_key: str,
    algorithm: str = "HS256",
) -> TenantScope:
    try:
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
        return TenantScope(
            user_id=UUID(payload["sub"]),
            role=UserRole(payload["role"]),
            country_code=CountryCode(payload["country_code"]),
            company_id=UUID(payload["company_id"]),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise AuthenticationError("Invalid or expired access token") from exc
