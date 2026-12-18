from fastapi import APIRouter, Depends

from treasury_sync.application.dtos.auth import TokenRequest, TokenResponse
from treasury_sync.application.use_cases.auth import AuthenticateUserUseCase
from treasury_sync.domain.ports import PasswordHasher, TokenService, UnitOfWork
from treasury_sync.presentation.dependencies import (
    get_password_hasher,
    get_token_service,
    get_uow,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Authenticate user and issue scoped JWT",
)
async def issue_token(
    payload: TokenRequest,
    uow: UnitOfWork = Depends(get_uow),
    password_hasher: PasswordHasher = Depends(get_password_hasher),
    token_service: TokenService = Depends(get_token_service),
) -> TokenResponse:
    use_case = AuthenticateUserUseCase(
        uow=uow,
        password_hasher=password_hasher,
        token_service=token_service,
    )
    return await use_case.execute(payload)
