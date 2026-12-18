from typing import Any
from uuid import UUID

from treasury_sync.domain.value_objects import CountryCode, UserRole
from treasury_sync.infrastructure.security.jwt import create_access_token
from treasury_sync.infrastructure.security.passwords import verify_password
from treasury_sync.infrastructure.security.pii_masker import mask_pii_dict


class ScryptPasswordHasher:
    def verify(self, plain_password: str, password_hash: str) -> bool:
        return verify_password(plain_password, password_hash)


class JWTTokenService:
    def __init__(self, *, secret_key: str, algorithm: str, expire_minutes: int) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._expire_minutes = expire_minutes

    def create_access_token(
        self,
        *,
        user_id: UUID,
        role: UserRole,
        country_code: CountryCode,
        company_id: UUID,
    ) -> str:
        return create_access_token(
            user_id=user_id,
            role=role,
            country_code=country_code,
            company_id=company_id,
            secret_key=self._secret_key,
            algorithm=self._algorithm,
            expire_minutes=self._expire_minutes,
        )


class DefaultPIIMasker:
    def mask_dict(self, data: Any) -> Any:
        return mask_pii_dict(data)
