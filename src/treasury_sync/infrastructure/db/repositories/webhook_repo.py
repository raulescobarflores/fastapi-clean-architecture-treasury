from typing import Any
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb

from treasury_sync.domain.value_objects import CountryCode


class PostgresWebhookEventRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def insert_if_new(
        self,
        *,
        event_id: UUID,
        external_event_id: str,
        event_type: str,
        country_code: CountryCode,
        company_id: UUID,
        payment_order_id: UUID | None,
        payload: dict[str, Any],
    ) -> bool:
        sql = """
            INSERT INTO erp_webhook_events (
                id, external_event_id, event_type, country_code,
                company_id, payment_order_id, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (external_event_id) DO NOTHING
            RETURNING id
        """
        async with self._conn.cursor() as cur:
            await cur.execute(
                sql,
                (
                    event_id,
                    external_event_id,
                    event_type,
                    country_code.value,
                    company_id,
                    payment_order_id,
                    Jsonb(payload),
                ),
            )
            inserted = await cur.fetchone()
        return inserted is not None
