from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Check API and PostgreSQL pool health")
async def health_check(request: Request) -> JSONResponse:
    pool = getattr(request.app.state, "db_pool", None)
    if pool is None:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ok", "database": "in_memory"},
        )
    try:
        async with pool.connection() as conn, conn.cursor() as cur:
            await cur.execute("SELECT 1")
            await cur.fetchone()
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ok", "database": "connected"},
        )
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "degraded", "database": "unavailable"},
        )
