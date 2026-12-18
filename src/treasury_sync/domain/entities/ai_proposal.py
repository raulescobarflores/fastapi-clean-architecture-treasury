from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from uuid import UUID

from treasury_sync.domain.exceptions import ConflictError
from treasury_sync.domain.value_objects import CountryCode


class AnomalyType(StrEnum):
    POTENTIAL_DUPLICATE = "POTENTIAL_DUPLICATE"
    OUTLIER_AMOUNT = "OUTLIER_AMOUNT"
    SUSPICIOUS_PATTERN = "SUSPICIOUS_PATTERN"


class ProposedAction(StrEnum):
    REJECT_ORDER = "REJECT_ORDER"
    FLAG_FOR_REVIEW = "FLAG_FOR_REVIEW"


class ProposalStatus(StrEnum):
    PENDING_HUMAN_CONFIRMATION = "PENDING_HUMAN_CONFIRMATION"
    CONFIRMED = "CONFIRMED"
    DISCARDED = "DISCARDED"


@dataclass(slots=True)
class AIAnalysisRun:
    id: UUID
    country_code: CountryCode
    company_id: UUID
    triggered_by: UUID
    model_name: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_usd: Decimal
    summary: str
    created_at: datetime


@dataclass(slots=True)
class AIActionProposal:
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
    created_at: datetime
    reviewed_by: UUID | None = None
    reviewed_at: datetime | None = None

    def confirm(self, reviewer_id: UUID) -> None:
        if self.status != ProposalStatus.PENDING_HUMAN_CONFIRMATION:
            raise ConflictError(f"Proposal '{self.id}' is already {self.status.value}")
        self.status = ProposalStatus.CONFIRMED
        self.reviewed_by = reviewer_id
        self.reviewed_at = datetime.now(UTC)

    def discard(self, reviewer_id: UUID) -> None:
        if self.status != ProposalStatus.PENDING_HUMAN_CONFIRMATION:
            raise ConflictError(f"Proposal '{self.id}' is already {self.status.value}")
        self.status = ProposalStatus.DISCARDED
        self.reviewed_by = reviewer_id
        self.reviewed_at = datetime.now(UTC)
