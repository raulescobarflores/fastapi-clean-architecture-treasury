from fastapi import APIRouter, Depends, Query

from treasury_sync.application.dtos.audit import AuditLogResponse
from treasury_sync.application.use_cases.audit import ListAuditLogsUseCase
from treasury_sync.domain.ports import UnitOfWork
from treasury_sync.domain.value_objects import TenantScope, UserRole
from treasury_sync.presentation.dependencies import get_uow, require_roles

router = APIRouter(prefix="/api/v1/audit-logs", tags=["Audit & Compliance"])


@router.get(
    "",
    response_model=list[AuditLogResponse],
    summary="List immutable audit logs with PII masked (Ley N° 21.719)",
)
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    scope: TenantScope = Depends(require_roles(UserRole.APPROVER, UserRole.REGIONAL_ADMIN)),
    uow: UnitOfWork = Depends(get_uow),
) -> list[AuditLogResponse]:
    return await ListAuditLogsUseCase(uow).execute(scope, limit=limit, offset=offset)
