from typing import Any
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import dict_row

from treasury_sync.domain.entities import PaymentOrder
from treasury_sync.domain.value_objects import (
    CountryCode,
    CurrencyCode,
    Money,
    PaymentStatus,
    TenantScope,
)

_SELECT_COLUMNS = """
    id, country_code, company_id, created_by, approved_by,
    beneficiary_name, beneficiary_tax_id, beneficiary_bank_account,
    amount, currency, description, status, rejection_reason,
    erp_reference_id, erp_sync_attempts, erp_last_error,
    created_at, updated_at, approved_at
"""


class PostgresPaymentOrderRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def create(self, order: PaymentOrder) -> PaymentOrder:
        sql = f"""
            INSERT INTO payment_orders (
                id, country_code, company_id, created_by, approved_by,
                beneficiary_name, beneficiary_tax_id, beneficiary_bank_account,
                amount, currency, description, status, rejection_reason,
                erp_reference_id, erp_sync_attempts, erp_last_error,
                created_at, updated_at, approved_at
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s
            )
            RETURNING {_SELECT_COLUMNS}
        """
        params = (
            order.id,
            order.country_code.value,
            order.company_id,
            order.created_by,
            order.approved_by,
            order.beneficiary_name,
            order.beneficiary_tax_id,
            order.beneficiary_bank_account,
            order.money.amount,
            order.money.currency.value,
            order.description,
            order.status.value,
            order.rejection_reason,
            order.erp_reference_id,
            order.erp_sync_attempts,
            order.erp_last_error,
            order.created_at,
            order.updated_at,
            order.approved_at,
        )
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, params)
            row = await cur.fetchone()
        return self._to_entity(row)

    async def get_by_id(
        self,
        order_id: UUID,
        scope: TenantScope,
        *,
        for_update: bool = False,
    ) -> PaymentOrder | None:
        clauses = ["id = %s"]
        params: list[Any] = [order_id]
        if not scope.is_regional:
            clauses.append("country_code = %s")
            clauses.append("company_id = %s")
            params.extend([scope.country_code.value, scope.company_id])

        lock_clause = " FOR UPDATE" if for_update else ""
        sql = f"""
            SELECT {_SELECT_COLUMNS}
            FROM payment_orders
            WHERE {' AND '.join(clauses)}
            {lock_clause}
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, tuple(params))
            row = await cur.fetchone()
        return self._to_entity(row) if row else None

    async def get_by_id_for_webhook(
        self,
        order_id: UUID,
        country_code: CountryCode,
        company_id: UUID,
        *,
        for_update: bool = False,
    ) -> PaymentOrder | None:
        lock_clause = " FOR UPDATE" if for_update else ""
        sql = f"""
            SELECT {_SELECT_COLUMNS}
            FROM payment_orders
            WHERE id = %s AND country_code = %s AND company_id = %s
            {lock_clause}
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, (order_id, country_code.value, company_id))
            row = await cur.fetchone()
        return self._to_entity(row) if row else None

    async def list_orders(
        self,
        scope: TenantScope,
        *,
        status: PaymentStatus | None = None,
        currency: CurrencyCode | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PaymentOrder]:
        clauses: list[str] = ["1 = 1"]
        params: list[Any] = []
        if not scope.is_regional:
            clauses.append("country_code = %s")
            clauses.append("company_id = %s")
            params.extend([scope.country_code.value, scope.company_id])
        if status is not None:
            clauses.append("status = %s")
            params.append(status.value)
        if currency is not None:
            clauses.append("currency = %s")
            params.append(currency.value)

        params.extend([limit, offset])
        sql = f"""
            SELECT {_SELECT_COLUMNS}
            FROM payment_orders
            WHERE {' AND '.join(clauses)}
            ORDER BY created_at DESC
            LIMIT %s OFFSET %s
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, tuple(params))
            rows = await cur.fetchall()
        return [self._to_entity(row) for row in rows]

    async def update(self, order: PaymentOrder) -> PaymentOrder:
        sql = f"""
            UPDATE payment_orders
            SET status = %s,
                approved_by = %s,
                approved_at = %s,
                rejection_reason = %s,
                erp_reference_id = %s,
                erp_sync_attempts = %s,
                erp_last_error = %s,
                updated_at = %s
            WHERE id = %s AND country_code = %s AND company_id = %s
            RETURNING {_SELECT_COLUMNS}
        """
        params = (
            order.status.value,
            order.approved_by,
            order.approved_at,
            order.rejection_reason,
            order.erp_reference_id,
            order.erp_sync_attempts,
            order.erp_last_error,
            order.updated_at,
            order.id,
            order.country_code.value,
            order.company_id,
        )
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, params)
            row = await cur.fetchone()
        return self._to_entity(row)

    async def record_erp_sync_result(
        self,
        order_id: UUID,
        *,
        attempts: int,
        erp_reference_id: str | None,
        last_error: str | None,
        mark_synced: bool,
    ) -> None:
        if mark_synced:
            sql = """
                UPDATE payment_orders
                SET status = 'SYNCED_ERP',
                    erp_reference_id = %s,
                    erp_sync_attempts = erp_sync_attempts + %s,
                    erp_last_error = NULL,
                    updated_at = NOW()
                WHERE id = %s AND status = 'APPROVED'
            """
            params = (erp_reference_id, attempts, order_id)
        else:
            sql = """
                UPDATE payment_orders
                SET erp_sync_attempts = erp_sync_attempts + %s,
                    erp_last_error = %s,
                    updated_at = NOW()
                WHERE id = %s
            """
            params = (attempts, last_error, order_id)

        async with self._conn.cursor() as cur:
            await cur.execute(sql, params)

    @staticmethod
    def _to_entity(row: dict[str, Any]) -> PaymentOrder:
        return PaymentOrder(
            id=row["id"],
            country_code=CountryCode(row["country_code"].strip()),
            company_id=row["company_id"],
            created_by=row["created_by"],
            approved_by=row["approved_by"],
            beneficiary_name=row["beneficiary_name"],
            beneficiary_tax_id=row["beneficiary_tax_id"],
            beneficiary_bank_account=row["beneficiary_bank_account"],
            money=Money(amount=row["amount"], currency=CurrencyCode(row["currency"].strip())),
            description=row["description"],
            status=PaymentStatus(row["status"]),
            rejection_reason=row["rejection_reason"],
            erp_reference_id=row["erp_reference_id"],
            erp_sync_attempts=row["erp_sync_attempts"],
            erp_last_error=row["erp_last_error"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            approved_at=row["approved_at"],
        )
