from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from treasury_sync.domain.entities import AnomalyType, PaymentOrder, ProposedAction


@dataclass(frozen=True, slots=True)
class DetectedAnomaly:
    payment_order_id: UUID
    anomaly_type: AnomalyType
    proposed_action: ProposedAction
    confidence_score: Decimal
    rationale: str


@dataclass(frozen=True, slots=True)
class AIAnalysisOutput:
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: Decimal
    summary: str
    anomalies: list[DetectedAnomaly]


class AIProvider(Protocol):
    async def analyze_anomalies(self, orders: list[PaymentOrder]) -> AIAnalysisOutput: ...
