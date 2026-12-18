from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from treasury_sync.domain.value_objects import CountryCode


@dataclass(slots=True)
class AuditLog:
    id: UUID
    country_code: CountryCode
    company_id: UUID
    actor_id: UUID | None
    action: str
    resource_type: str
    resource_id: UUID
    masked_changes: dict[str, Any]
    created_at: datetime
