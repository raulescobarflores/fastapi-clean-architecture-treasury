from datetime import UTC, datetime
from uuid import UUID, uuid4

from treasury_sync.application.dtos.ai import (
    AIProposalResponse,
    AnalyzeAnomaliesResponse,
    ConfirmProposalRequest,
)
from treasury_sync.domain.entities import (
    AIActionProposal,
    AIAnalysisRun,
    AuditLog,
    ProposalStatus,
    ProposedAction,
)
from treasury_sync.domain.exceptions import NotFoundError
from treasury_sync.domain.ports import AIProvider, UnitOfWork
from treasury_sync.domain.value_objects import PaymentStatus, TenantScope


class AIAnomalyUseCases:
    def __init__(self, uow: UnitOfWork, ai_provider: AIProvider) -> None:
        self._uow = uow
        self._ai_provider = ai_provider

    async def analyze_pending_orders(self, scope: TenantScope) -> AnalyzeAnomaliesResponse:
        async with self._uow as uow:
            pending_orders = await uow.payment_orders.list_orders(
                scope,
                status=PaymentStatus.PENDING_APPROVAL,
                limit=100,
                offset=0,
            )

        analysis = await self._ai_provider.analyze_anomalies(pending_orders)
        now = datetime.now(UTC)
        run_id = uuid4()
        order_map = {order.id: order for order in pending_orders}

        run = AIAnalysisRun(
            id=run_id,
            country_code=scope.country_code,
            company_id=scope.company_id,
            triggered_by=scope.user_id,
            model_name=analysis.model_name,
            prompt_tokens=analysis.prompt_tokens,
            completion_tokens=analysis.completion_tokens,
            estimated_cost_usd=analysis.estimated_cost_usd,
            summary=analysis.summary,
            created_at=now,
        )

        proposals: list[AIActionProposal] = []
        for item in analysis.anomalies:
            target_order = order_map.get(item.payment_order_id)
            if target_order is None:
                continue
            proposals.append(
                AIActionProposal(
                    id=uuid4(),
                    analysis_run_id=run_id,
                    country_code=target_order.country_code,
                    company_id=target_order.company_id,
                    payment_order_id=target_order.id,
                    anomaly_type=item.anomaly_type,
                    proposed_action=item.proposed_action,
                    confidence_score=item.confidence_score,
                    rationale=item.rationale,
                    status=ProposalStatus.PENDING_HUMAN_CONFIRMATION,
                    created_at=now,
                )
            )

        async with self._uow as uow:
            await uow.ai.create_run(run)
            await uow.ai.create_proposals(proposals)
            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=scope.country_code,
                    company_id=scope.company_id,
                    actor_id=scope.user_id,
                    action="AI_ANOMALY_ANALYSIS_RUN",
                    resource_type="ai_analysis_run",
                    resource_id=run.id,
                    masked_changes={
                        "model_name": run.model_name,
                        "prompt_tokens": run.prompt_tokens,
                        "completion_tokens": run.completion_tokens,
                        "estimated_cost_usd": str(run.estimated_cost_usd),
                        "proposals_created": len(proposals),
                    },
                    created_at=now,
                )
            )
            await uow.commit()

        return AnalyzeAnomaliesResponse(
            analysis_run_id=run.id,
            model_name=run.model_name,
            prompt_tokens=run.prompt_tokens,
            completion_tokens=run.completion_tokens,
            estimated_cost_usd=run.estimated_cost_usd,
            summary=run.summary,
            proposals=[AIProposalResponse.from_entity(p) for p in proposals],
        )

    async def confirm_proposal(
        self,
        proposal_id: UUID,
        request: ConfirmProposalRequest,
        scope: TenantScope,
    ) -> AIProposalResponse:
        """Human-in-the-loop confirmation: only mutates payment_orders when confirmed."""
        async with self._uow as uow:
            proposal = await uow.ai.get_proposal(proposal_id, scope, for_update=True)
            if proposal is None:
                raise NotFoundError("AIActionProposal", str(proposal_id))

            if request.confirm:
                proposal.confirm(scope.user_id)
                if proposal.proposed_action == ProposedAction.REJECT_ORDER:
                    order = await uow.payment_orders.get_by_id(
                        proposal.payment_order_id, scope, for_update=True
                    )
                    if order is not None and order.status == PaymentStatus.PENDING_APPROVAL:
                        reason = request.note or f"AI proposal confirmed: {proposal.rationale}"
                        order.reject(reason)
                        await uow.payment_orders.update(order)
            else:
                proposal.discard(scope.user_id)

            await uow.ai.update_proposal(proposal)
            await uow.audit_logs.create(
                AuditLog(
                    id=uuid4(),
                    country_code=proposal.country_code,
                    company_id=proposal.company_id,
                    actor_id=scope.user_id,
                    action=(
                        "AI_PROPOSAL_CONFIRMED" if request.confirm else "AI_PROPOSAL_DISCARDED"
                    ),
                    resource_type="ai_action_proposal",
                    resource_id=proposal.id,
                    masked_changes={
                        "payment_order_id": str(proposal.payment_order_id),
                        "proposed_action": proposal.proposed_action.value,
                        "status": proposal.status.value,
                        "note": request.note,
                    },
                    created_at=datetime.now(UTC),
                )
            )
            await uow.commit()

        return AIProposalResponse.from_entity(proposal)
