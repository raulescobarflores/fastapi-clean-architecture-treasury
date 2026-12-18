from uuid import UUID

from fastapi import APIRouter, Depends

from treasury_sync.application.dtos.ai import (
    AIProposalResponse,
    AnalyzeAnomaliesResponse,
    ConfirmProposalRequest,
)
from treasury_sync.application.use_cases.ai_anomalies import AIAnomalyUseCases
from treasury_sync.domain.ports import AIProvider, UnitOfWork
from treasury_sync.domain.value_objects import TenantScope, UserRole
from treasury_sync.presentation.dependencies import (
    get_ai_provider,
    get_uow,
    require_roles,
)

router = APIRouter(prefix="/api/v1/ai", tags=["AI Risk & Human-in-the-Loop"])


@router.post(
    "/analyze-anomalies",
    response_model=AnalyzeAnomaliesResponse,
    summary="Analyze pending payment orders for duplicates/outliers and create HITL proposals",
)
async def analyze_anomalies(
    scope: TenantScope = Depends(require_roles(UserRole.APPROVER, UserRole.REGIONAL_ADMIN)),
    uow: UnitOfWork = Depends(get_uow),
    ai_provider: AIProvider = Depends(get_ai_provider),
) -> AnalyzeAnomaliesResponse:
    return await AIAnomalyUseCases(uow=uow, ai_provider=ai_provider).analyze_pending_orders(scope)


@router.post(
    "/proposals/{proposal_id}/confirm",
    response_model=AIProposalResponse,
    summary="Confirm or discard an AI action proposal before mutating real treasury data",
)
async def confirm_ai_proposal(
    proposal_id: UUID,
    payload: ConfirmProposalRequest,
    scope: TenantScope = Depends(require_roles(UserRole.APPROVER, UserRole.REGIONAL_ADMIN)),
    uow: UnitOfWork = Depends(get_uow),
    ai_provider: AIProvider = Depends(get_ai_provider),
) -> AIProposalResponse:
    return await AIAnomalyUseCases(uow=uow, ai_provider=ai_provider).confirm_proposal(
        proposal_id, payload, scope
    )
