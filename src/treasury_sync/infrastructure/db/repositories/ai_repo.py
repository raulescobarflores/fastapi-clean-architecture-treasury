from typing import Any
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import dict_row

from treasury_sync.domain.entities import (
    AIActionProposal,
    AIAnalysisRun,
    AnomalyType,
    ProposalStatus,
    ProposedAction,
)
from treasury_sync.domain.value_objects import CountryCode, TenantScope


class PostgresAIRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def create_run(self, run: AIAnalysisRun) -> AIAnalysisRun:
        sql = """
            INSERT INTO ai_analysis_runs (
                id, country_code, company_id, triggered_by, model_name,
                prompt_tokens, completion_tokens, estimated_cost_usd, summary, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                sql,
                (
                    run.id,
                    run.country_code.value,
                    run.company_id,
                    run.triggered_by,
                    run.model_name,
                    run.prompt_tokens,
                    run.completion_tokens,
                    run.estimated_cost_usd,
                    run.summary,
                    run.created_at,
                ),
            )
        return run

    async def create_proposals(self, proposals: list[AIActionProposal]) -> list[AIActionProposal]:
        if not proposals:
            return []
        sql = """
            INSERT INTO ai_action_proposals (
                id, analysis_run_id, country_code, company_id, payment_order_id,
                anomaly_type, proposed_action, confidence_score, rationale,
                status, reviewed_by, reviewed_at, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        rows = [
            (
                p.id,
                p.analysis_run_id,
                p.country_code.value,
                p.company_id,
                p.payment_order_id,
                p.anomaly_type.value,
                p.proposed_action.value,
                p.confidence_score,
                p.rationale,
                p.status.value,
                p.reviewed_by,
                p.reviewed_at,
                p.created_at,
            )
            for p in proposals
        ]
        async with self._conn.cursor() as cur:
            await cur.executemany(sql, rows)
        return proposals

    async def get_proposal(
        self,
        proposal_id: UUID,
        scope: TenantScope,
        *,
        for_update: bool = False,
    ) -> AIActionProposal | None:
        clauses = ["id = %s"]
        params: list[Any] = [proposal_id]
        if not scope.is_regional:
            clauses.append("country_code = %s")
            clauses.append("company_id = %s")
            params.extend([scope.country_code.value, scope.company_id])

        lock_clause = " FOR UPDATE" if for_update else ""
        sql = f"""
            SELECT id, analysis_run_id, country_code, company_id, payment_order_id,
                   anomaly_type, proposed_action, confidence_score, rationale,
                   status, reviewed_by, reviewed_at, created_at
            FROM ai_action_proposals
            WHERE {' AND '.join(clauses)}
            {lock_clause}
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, tuple(params))
            row = await cur.fetchone()
        return self._to_proposal(row) if row else None

    async def update_proposal(self, proposal: AIActionProposal) -> AIActionProposal:
        sql = """
            UPDATE ai_action_proposals
            SET status = %s,
                reviewed_by = %s,
                reviewed_at = %s
            WHERE id = %s AND country_code = %s AND company_id = %s
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                sql,
                (
                    proposal.status.value,
                    proposal.reviewed_by,
                    proposal.reviewed_at,
                    proposal.id,
                    proposal.country_code.value,
                    proposal.company_id,
                ),
            )
        return proposal

    @staticmethod
    def _to_proposal(row: dict[str, Any]) -> AIActionProposal:
        return AIActionProposal(
            id=row["id"],
            analysis_run_id=row["analysis_run_id"],
            country_code=CountryCode(row["country_code"].strip()),
            company_id=row["company_id"],
            payment_order_id=row["payment_order_id"],
            anomaly_type=AnomalyType(row["anomaly_type"]),
            proposed_action=ProposedAction(row["proposed_action"]),
            confidence_score=row["confidence_score"],
            rationale=row["rationale"],
            status=ProposalStatus(row["status"]),
            reviewed_by=row["reviewed_by"],
            reviewed_at=row["reviewed_at"],
            created_at=row["created_at"],
        )
