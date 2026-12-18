from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import dict_row

from treasury_sync.domain.entities import User
from treasury_sync.domain.value_objects import CountryCode, UserRole


class PostgresUserRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self._conn = conn

    async def get_by_email(self, email: str) -> User | None:
        sql = """
            SELECT id, email, password_hash, full_name, role, country_code,
                   company_id, is_active, created_at
            FROM users
            WHERE lower(email) = lower(%s)
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, (email,))
            row = await cur.fetchone()
        return self._to_entity(row) if row else None

    async def get_by_id(self, user_id: UUID) -> User | None:
        sql = """
            SELECT id, email, password_hash, full_name, role, country_code,
                   company_id, is_active, created_at
            FROM users
            WHERE id = %s
        """
        async with self._conn.cursor(row_factory=dict_row) as cur:
            await cur.execute(sql, (user_id,))
            row = await cur.fetchone()
        return self._to_entity(row) if row else None

    @staticmethod
    def _to_entity(row: dict) -> User:
        return User(
            id=row["id"],
            email=row["email"],
            password_hash=row["password_hash"],
            full_name=row["full_name"],
            role=UserRole(row["role"]),
            country_code=CountryCode(row["country_code"].strip()),
            company_id=row["company_id"],
            is_active=row["is_active"],
            created_at=row["created_at"],
        )
