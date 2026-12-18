from typing import Any

from psycopg import AsyncConnection
from psycopg.rows import dict_row

from treasury_sync.domain.ports.repositories import CashflowRow
from treasury_sync.domain.value_objects import (
    CountryCode,
    CurrencyCode,
    PaymentStatus,
    TenantScope,
)


class PostgresReportRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def get_cashflow(
        self,
        scope: TenantScope,
        *,
        country_code: CountryCode | None = None,
        currency: CurrencyCode | None = None,
    ) -> list[CashflowRow]:
        clauses: list[str] = ["1 = 1"]
        params: list[Any] = []

        if not scope.is_regional:
            clauses.append("po.country_code = %s")
            clauses.append("po.company_id = %s")
            params.extend([scope.country_code.value, scope.company_id])
        elif country_code is not None:
            clauses.append("po.country_code = %s")
            params.append(country_code.value)

        if currency is not None:
            clauses.append("po.currency = %s")
            params.append(currency.value)

        sql = f"""
            WITH scoped_orders AS (
                SELECT
                    po.country_code,
                    po.company_id,
                    po.currency,
                    po.status,
                    po.amount
                FROM payment_orders po
                WHERE {' AND '.join(clauses)}
            ),
            aggregated AS (
                SELECT
                    so.country_code,
                    so.company_id,
                    so.currency,
                    so.status,
                    COUNT(*)::INT AS order_count,
                    COALESCE(SUM(so.amount), 0)::NUMERIC(18, 2) AS total_amount
                FROM scoped_orders so
                GROUP BY so.country_code, so.company_id, so.currency, so.status
            )
            SELECT
                a.country_code,
                a.company_id,
                c.legal_name AS company_name,
                a.currency,
                a.status,
                a.order_count,
                a.total_amount
            FROM aggregated a
            INNER JOIN companies c ON c.id = a.company_id
            ORDER BY a.country_code, c.legal_name, a.currency, a.status
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, tuple(params))
            rows = await cur.fetchall()

        return [
            CashflowRow(
                country_code=CountryCode(row["country_code"].strip()),
                company_id=row["company_id"],
                company_name=row["company_name"],
                currency=CurrencyCode(row["currency"].strip()),
                status=PaymentStatus(row["status"]),
                order_count=row["order_count"],
                total_amount=row["total_amount"],
            )
            for row in rows
        ]
