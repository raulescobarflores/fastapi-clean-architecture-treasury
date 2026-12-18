from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from treasury_sync.domain.entities import (
    AIActionProposal,
    AnomalyType,
    ProposalStatus,
    ProposedAction,
)
from treasury_sync.domain.value_objects import CountryCode


class AIProposalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    analysis_run_id: UUID
    country_code: CountryCode
    company_id: UUID
    payment_order_id: UUID
    anomaly_type: AnomalyType
    proposed_action: ProposedAction
    confidence_score: Decimal
    rationale: str
    status: ProposalStatus
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    created_at: datetime

    @classmethod
    def from_entity(cls, proposal: AIActionProposal) -> "AIProposalResponse":
        return cls(
            id=proposal.id,
            analysis_run_id=proposal.analysis_run_id,
            country_code=proposal.country_code,
            company_id=proposal.company_id,
            payment_order_id=proposal.payment_order_id,
            anomaly_type=proposal.anomaly_type,
            proposed_action=proposal.proposed_action,
            confidence_score=proposal.confidence_score,
            rationale=proposal.rationale,
            status=proposal.status,
            reviewed_by=proposal.reviewed_by,
            reviewed_at=proposal.reviewed_at,
            created_at=proposal.created_at,
        )


class AnalyzeAnomaliesResponse(BaseModel):
    analysis_run_id: UUID
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: Decimal
    summary: str
    proposals: list[AIProposalResponse]


class ConfirmProposalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: bool
    note: str | None = None
