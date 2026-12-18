from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from treasury_sync.domain.entities import AuditLog
from treasury_sync.domain.value_objects import CountryCode, TenantScope


class PostgresAuditLogRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def create(self, log: AuditLog) -> AuditLog:
        sql = """
            INSERT INTO audit_logs (
                id, country_code, company_id, actor_id,
                action, resource_type, resource_id, masked_changes, created_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                sql,
                (
                    log.id,
                    log.country_code.value,
                    log.company_id,
                    log.actor_id,
                    log.action,
                    log.resource_type,
                    log.resource_id,
                    Jsonb(log.masked_changes),
                    log.created_at,
                ),
            )
        return log

    async def list_logs(
        self,
        scope: TenantScope,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditLog]:
        clauses: list[str] = ["1 = 1"]
        params: list[Any] = []
        if not scope.is_regional:
            clauses.append("country_code = %s")
            clauses.append("company_id = %s")
            params.extend([scope.country_code.value, scope.company_id])
        params.extend([limit, offset])

        sql = f"""
            SELECT id, country_code, company_id, actor_id,
                   action, resource_type, resource_id, masked_changes, created_at
            FROM audit_logs
            WHERE {' AND '.join(clauses)}
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, tuple(params))
            rows = await cur.fetchall()

        return [
            AuditLog(
                id=row["id"],
                country_code=CountryCode(row["country_code"].strip()),
                company_id=row["company_id"],
                actor_id=row["actor_id"],
                action=row["action"],
                resource_type=row["resource_type"],
                resource_id=row["resource_id"],
                masked_changes=row["masked_changes"],
                created_at=row["created_at"],
            )
            for row in rows
        ]
