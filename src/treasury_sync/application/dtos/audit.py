from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from treasury_sync.domain.entities import AuditLog
from treasury_sync.domain.value_objects import CountryCode


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    country_code: CountryCode
    company_id: UUID
    actor_id: UUID | None
    action: str
    resource_type: str
    resource_id: UUID
    masked_changes: dict[str, Any]
    created_at: datetime

    @classmethod
    def from_entity(cls, log: AuditLog) -> "AuditLogResponse":
        return cls(
            id=log.id,
            country_code=log.country_code,
            company_id=log.company_id,
            actor_id=log.actor_id,
            action=log.action,
            resource_type=log.resource_type,
            resource_id=log.resource_id,
            masked_changes=log.masked_changes,
            created_at=log.created_at,
        )
