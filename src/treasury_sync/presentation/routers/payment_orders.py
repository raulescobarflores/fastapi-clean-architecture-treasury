from collections.abc import Callable
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, status

from treasury_sync.application.dtos.payment_orders import (
    CreatePaymentOrderRequest,
    PaymentOrderResponse,
    RejectPaymentOrderRequest,
)
from treasury_sync.application.use_cases.erp_sync import SyncPaymentOrderToERPUseCase
from treasury_sync.application.use_cases.payment_orders import PaymentOrderUseCases
from treasury_sync.domain.ports import ERPClient, PIIMasker, UnitOfWork
from treasury_sync.domain.value_objects import (
    CurrencyCode,
    PaymentStatus,
    TenantScope,
    UserRole,
)
from treasury_sync.presentation.dependencies import (
    get_current_scope,
    get_erp_client,
    get_pii_masker,
    get_uow,
    get_uow_factory,
    require_roles,
)

router = APIRouter(prefix="/api/v1/payment-orders", tags=["Payment Orders"])


@router.post(
    "",
    response_model=PaymentOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new payment order within the caller's company scope",
)
async def create_payment_order(
    payload: CreatePaymentOrderRequest,
    scope: TenantScope = Depends(
        require_roles(UserRole.ANALYST, UserRole.APPROVER, UserRole.REGIONAL_ADMIN)
    ),
    uow: UnitOfWork = Depends(get_uow),
    pii_masker: PIIMasker = Depends(get_pii_masker),
) -> PaymentOrderResponse:
    return await PaymentOrderUseCases(uow, pii_masker=pii_masker).create_order(payload, scope)


@router.get(
    "",
    response_model=list[PaymentOrderResponse],
    summary="List payment orders filtered by country/company scope",
)
async def list_payment_orders(
    status_filter: PaymentStatus | None = Query(default=None, alias="status"),
    currency: CurrencyCode | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    scope: TenantScope = Depends(get_current_scope),
    uow: UnitOfWork = Depends(get_uow),
) -> list[PaymentOrderResponse]:
    return await PaymentOrderUseCases(uow).list_orders(
        scope, status=status_filter, currency=currency, limit=limit, offset=offset
    )


@router.get(
    "/{order_id}",
    response_model=PaymentOrderResponse,
    summary="Get a single payment order within the caller's scope",
)
async def get_payment_order(
    order_id: UUID,
    scope: TenantScope = Depends(get_current_scope),
    uow: UnitOfWork = Depends(get_uow),
) -> PaymentOrderResponse:
    return await PaymentOrderUseCases(uow).get_order(order_id, scope)


@router.post(
    "/{order_id}/submit",
    response_model=PaymentOrderResponse,
    summary="Submit a DRAFT payment order for approval",
)
async def submit_payment_order(
    order_id: UUID,
    scope: TenantScope = Depends(
        require_roles(UserRole.ANALYST, UserRole.APPROVER, UserRole.REGIONAL_ADMIN)
    ),
    uow: UnitOfWork = Depends(get_uow),
) -> PaymentOrderResponse:
    return await PaymentOrderUseCases(uow).submit_order(order_id, scope)


@router.post(
    "/{order_id}/approve",
    response_model=PaymentOrderResponse,
    summary="Approve a payment order (FOR UPDATE lock) and trigger async ERP sync",
)
async def approve_payment_order(
    order_id: UUID,
    background_tasks: BackgroundTasks,
    scope: TenantScope = Depends(require_roles(UserRole.APPROVER, UserRole.REGIONAL_ADMIN)),
    uow: UnitOfWork = Depends(get_uow),
    uow_factory: Callable[[], UnitOfWork] = Depends(get_uow_factory),
    erp_client: ERPClient = Depends(get_erp_client),
) -> PaymentOrderResponse:
    approved_order = await PaymentOrderUseCases(uow).approve_order(order_id, scope)
    sync_use_case = SyncPaymentOrderToERPUseCase(uow=uow_factory(), erp_client=erp_client)
    background_tasks.add_task(sync_use_case.execute, approved_order)
    return PaymentOrderResponse.from_entity(approved_order)


@router.post(
    "/{order_id}/reject",
    response_model=PaymentOrderResponse,
    summary="Reject a pending payment order with mandatory reason",
)
async def reject_payment_order(
    order_id: UUID,
    payload: RejectPaymentOrderRequest,
    scope: TenantScope = Depends(require_roles(UserRole.APPROVER, UserRole.REGIONAL_ADMIN)),
    uow: UnitOfWork = Depends(get_uow),
) -> PaymentOrderResponse:
    return await PaymentOrderUseCases(uow).reject_order(order_id, payload, scope)
