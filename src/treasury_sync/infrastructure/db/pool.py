from psycopg_pool import AsyncConnectionPool

from treasury_sync.config import Settings


def create_db_pool(settings: Settings) -> AsyncConnectionPool:
    """Create an async psycopg connection pool (opened explicitly during lifespan)."""
    return AsyncConnectionPool(
        conninfo=settings.database_url,
        min_size=settings.db_pool_min_size,
        max_size=settings.db_pool_max_size,
        open=False,
    )
