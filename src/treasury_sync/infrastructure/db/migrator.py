import argparse
import asyncio
from pathlib import Path

import psycopg

from treasury_sync.config import get_settings

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parents[4] / "migrations"


def _list_up_migrations(migrations_dir: Path) -> list[Path]:
    return sorted(migrations_dir.glob("*.up.sql"))


async def _ensure_migrations_table(conn: psycopg.AsyncConnection) -> None:
    await conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version     VARCHAR(128) PRIMARY KEY,
            applied_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )
        """
    )


async def apply_migrations(
    database_url: str,
    migrations_dir: Path = DEFAULT_MIGRATIONS_DIR,
) -> list[str]:
    """Apply all pending *.up.sql migrations in lexical order."""
    applied: list[str] = []
    async with await psycopg.AsyncConnection.connect(database_url, autocommit=False) as conn:
        await _ensure_migrations_table(conn)
        await conn.commit()

        async with conn.cursor() as cur:
            await cur.execute("SELECT version FROM schema_migrations")
            existing = {row[0] for row in await cur.fetchall()}

        up_files = await asyncio.to_thread(_list_up_migrations, migrations_dir)
        for sql_file in up_files:
            version = sql_file.name.removesuffix(".up.sql")
            if version in existing:
                continue
            sql = sql_file.read_text(encoding="utf-8")
            async with conn.transaction():
                await conn.execute(sql)
                await conn.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (version,),
                )
            applied.append(version)
    return applied


async def rollback_migrations(
    database_url: str,
    steps: int = 1,
    migrations_dir: Path = DEFAULT_MIGRATIONS_DIR,
) -> list[str]:
    """Rollback the last N applied migrations using their *.down.sql counterparts."""
    rolled_back: list[str] = []
    async with await psycopg.AsyncConnection.connect(database_url, autocommit=False) as conn:
        await _ensure_migrations_table(conn)
        await conn.commit()

        async with conn.cursor() as cur:
            await cur.execute(
                "SELECT version FROM schema_migrations ORDER BY version DESC LIMIT %s",
                (steps,),
            )
            versions = [row[0] for row in await cur.fetchall()]

        for version in versions:
            down_file = migrations_dir / f"{version}.down.sql"
            if not down_file.exists():
                raise FileNotFoundError(f"Missing down migration file: {down_file}")
            sql = down_file.read_text(encoding="utf-8")
            async with conn.transaction():
                await conn.execute(sql)
                await conn.execute(
                    "DELETE FROM schema_migrations WHERE version = %s",
                    (version,),
                )
            rolled_back.append(version)
    return rolled_back


def main() -> None:
    parser = argparse.ArgumentParser(description="TreasurySync SQL migration runner")
    parser.add_argument("direction", choices=["up", "down"])
    parser.add_argument("--steps", type=int, default=1, help="Number of down migrations to run")
    parser.add_argument("--database-url", type=str, default=None)
    args = parser.parse_args()

    db_url = args.database_url or get_settings().database_url
    if args.direction == "up":
        applied = asyncio.run(apply_migrations(db_url))
        print(f"Applied migrations: {applied or 'none'}")
    else:
        reverted = asyncio.run(rollback_migrations(db_url, steps=args.steps))
        print(f"Reverted migrations: {reverted or 'none'}")


if __name__ == "__main__":
    main()
