from treasury_sync.application.dtos.audit import AuditLogResponse
from treasury_sync.domain.ports import UnitOfWork
from treasury_sync.domain.value_objects import TenantScope


class ListAuditLogsUseCase:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    async def execute(
        self,
        scope: TenantScope,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AuditLogResponse]:
        async with self._uow as uow:
            logs = await uow.audit_logs.list_logs(scope, limit=limit, offset=offset)
        return [AuditLogResponse.from_entity(log) for log in logs]
