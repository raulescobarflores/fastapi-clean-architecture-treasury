from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from treasury_sync.config import Settings, get_settings
from treasury_sync.domain.exceptions import AuthenticationError, AuthorizationError
from treasury_sync.domain.ports import (
    AIProvider,
    ERPClient,
    PasswordHasher,
    PIIMasker,
    TokenService,
    UnitOfWork,
)
from treasury_sync.domain.value_objects import TenantScope, UserRole
from treasury_sync.infrastructure.db.unit_of_work import PostgresUnitOfWork
from treasury_sync.infrastructure.security.adapters import (
    DefaultPIIMasker,
    JWTTokenService,
    ScryptPasswordHasher,
)
from treasury_sync.infrastructure.security.jwt import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_uow_factory(request: Request) -> Callable[[], UnitOfWork]:
    factory = getattr(request.app.state, "uow_factory", None)
    if factory is not None:
        return factory
    return lambda: PostgresUnitOfWork(request.app.state.db_pool)


def get_uow(request: Request) -> UnitOfWork:
    return get_uow_factory(request)()


def get_password_hasher() -> PasswordHasher:
    return ScryptPasswordHasher()


def get_token_service(settings: Settings = Depends(get_settings)) -> TokenService:
    return JWTTokenService(
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
        expire_minutes=settings.jwt_expire_minutes,
    )


def get_pii_masker() -> PIIMasker:
    return DefaultPIIMasker()


def get_erp_client(request: Request) -> ERPClient:
    return request.app.state.erp_client


def get_ai_provider(request: Request) -> AIProvider:
    return request.app.state.ai_provider


def get_current_scope(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
) -> TenantScope:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing Bearer access token")
    return decode_access_token(
        credentials.credentials,
        secret_key=settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def require_roles(*allowed_roles: UserRole) -> Callable[[TenantScope], TenantScope]:
    def _checker(scope: TenantScope = Depends(get_current_scope)) -> TenantScope:
        if scope.role not in allowed_roles:
            raise AuthorizationError(
                f"Role '{scope.role.value}' is not authorized for this operation"
            )
        return scope

    return _checker
