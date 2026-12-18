from dataclasses import dataclass
from uuid import UUID

from treasury_sync.domain.value_objects.country import CountryCode
from treasury_sync.domain.value_objects.role import UserRole


@dataclass(frozen=True, slots=True)
class TenantScope:
    """Represents the authenticated actor's country/company isolation boundary."""

    user_id: UUID
    role: UserRole
    country_code: CountryCode
    company_id: UUID

    @property
    def is_regional(self) -> bool:
        return self.role == UserRole.REGIONAL_ADMIN
