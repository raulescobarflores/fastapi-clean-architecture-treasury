from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from treasury_sync.domain.value_objects import CountryCode, CurrencyCode


@dataclass(slots=True)
class Company:
    id: UUID
    country_code: CountryCode
    legal_name: str
    tax_id: str
    default_currency: CurrencyCode
    created_at: datetime
