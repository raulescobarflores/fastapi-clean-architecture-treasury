from typing import Any, Protocol
from uuid import UUID

from treasury_sync.domain.value_objects import CountryCode, UserRole


class PasswordHasher(Protocol):
    def verify(self, plain_password: str, password_hash: str) -> bool: ...


class TokenService(Protocol):
    def create_access_token(
        self,
        *,
        user_id: UUID,
        role: UserRole,
        country_code: CountryCode,
        company_id: UUID,
    ) -> str: ...


class PIIMasker(Protocol):
    def mask_dict(self, data: Any) -> Any: ...
