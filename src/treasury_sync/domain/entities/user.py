from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from treasury_sync.domain.value_objects import CountryCode, UserRole


@dataclass(slots=True)
class User:
    id: UUID
    email: str
    password_hash: str
    full_name: str
    role: UserRole
    country_code: CountryCode
    company_id: UUID
    is_active: bool
    created_at: datetime
