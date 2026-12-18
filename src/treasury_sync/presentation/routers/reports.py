from fastapi import APIRouter, Depends, Query

from treasury_sync.application.dtos.reports import CashflowReportResponse
from treasury_sync.application.use_cases.reports import GetCashflowReportUseCase
from treasury_sync.domain.ports import UnitOfWork
from treasury_sync.domain.value_objects import CountryCode, CurrencyCode, TenantScope
from treasury_sync.presentation.dependencies import get_current_scope, get_uow

router = APIRouter(prefix="/api/v1/reports", tags=["Treasury Reports"])


@router.get(
    "/cashflow",
    response_model=CashflowReportResponse,
    summary="Consolidated cashflow report by country, company, currency, and status (raw SQL CTE)",
)
async def get_cashflow_report(
    country_code: CountryCode | None = Query(
        default=None,
        description="Optional country filter (only effective for regional_admin)",
    ),
    currency: CurrencyCode | None = Query(default=None),
    scope: TenantScope = Depends(get_current_scope),
    uow: UnitOfWork = Depends(get_uow),
) -> CashflowReportResponse:
    return await GetCashflowReportUseCase(uow).execute(
        scope, country_code=country_code, currency=currency
    )
