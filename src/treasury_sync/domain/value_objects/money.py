from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from treasury_sync.domain.exceptions import ValidationError


class CurrencyCode(StrEnum):
    CLP = "CLP"
    PEN = "PEN"
    COP = "COP"
    MXN = "MXN"
    USD = "USD"


@dataclass(frozen=True, slots=True)
class Money:
    amount: Decimal
    currency: CurrencyCode

    def __post_init__(self) -> None:
        if not isinstance(self.amount, Decimal):
            object.__setattr__(self, "amount", Decimal(str(self.amount)))
        if self.amount <= Decimal("0"):
            raise ValidationError("Money amount must be strictly greater than zero")
        if self.amount.as_tuple().exponent < -2:
            raise ValidationError("Money amount cannot have more than 2 decimal places")
