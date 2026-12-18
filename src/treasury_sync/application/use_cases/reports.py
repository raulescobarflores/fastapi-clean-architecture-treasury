from treasury_sync.application.dtos.reports import CashflowItemResponse, CashflowReportResponse
from treasury_sync.domain.ports import UnitOfWork
from treasury_sync.domain.value_objects import CountryCode, CurrencyCode, TenantScope


class GetCashflowReportUseCase:
    def __init__(self, uow: UnitOfWork) -> None:
        self._uow = uow

    async def execute(
        self,
        scope: TenantScope,
        *,
        country_code: CountryCode | None = None,
        currency: CurrencyCode | None = None,
    ) -> CashflowReportResponse:
        async with self._uow as uow:
            rows = await uow.reports.get_cashflow(
                scope,
                country_code=country_code,
                currency=currency,
            )
        items = [CashflowItemResponse.model_validate(row) for row in rows]
        return CashflowReportResponse(items=items, total_rows=len(items))
