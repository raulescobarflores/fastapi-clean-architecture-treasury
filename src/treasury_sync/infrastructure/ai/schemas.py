from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from treasury_sync.domain.entities import AnomalyType, ProposedAction

# Pricing per 1M tokens (USD)
MODEL_PRICING_PER_MILLION: dict[str, tuple[Decimal, Decimal]] = {
    "gpt-4o-mini": (Decimal("0.15"), Decimal("0.60")),
    "gpt-4o": (Decimal("2.50"), Decimal("10.00")),
    "mock-anomaly-detector-v1": (Decimal("0.00"), Decimal("0.00")),
}


class LLMAnomalyItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    payment_order_id: UUID
    anomaly_type: AnomalyType
    proposed_action: ProposedAction
    confidence_score: Decimal = Field(ge=Decimal("0"), le=Decimal("1"))
    rationale: str = Field(min_length=5, max_length=500)


class LLMAnomalyResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=5, max_length=1000)
    anomalies: list[LLMAnomalyItem] = Field(default_factory=list)


def estimate_cost_usd(model_name: str, prompt_tokens: int, completion_tokens: int) -> Decimal:
    input_price, output_price = MODEL_PRICING_PER_MILLION.get(
        model_name, (Decimal("0.50"), Decimal("1.50"))
    )
    cost = (
        Decimal(prompt_tokens) * input_price + Decimal(completion_tokens) * output_price
    ) / Decimal("1000000")
    return cost.quantize(Decimal("0.000001"))
