from treasury_sync.application.dtos.auth import TokenRequest, TokenResponse
from treasury_sync.domain.exceptions import AuthenticationError
from treasury_sync.domain.ports import PasswordHasher, TokenService, UnitOfWork


class AuthenticateUserUseCase:
    def __init__(
        self,
        uow: UnitOfWork,
        password_hasher: PasswordHasher,
        token_service: TokenService,
    ) -> None:
        self._uow = uow
        self._password_hasher = password_hasher
        self._token_service = token_service

    async def execute(self, request: TokenRequest) -> TokenResponse:
        async with self._uow as uow:
            user = await uow.users.get_by_email(request.email)
            if not user or not user.is_active:
                raise AuthenticationError("Invalid email or password")
            if not self._password_hasher.verify(request.password, user.password_hash):
                raise AuthenticationError("Invalid email or password")

        token = self._token_service.create_access_token(
            user_id=user.id,
            role=user.role,
            country_code=user.country_code,
            company_id=user.company_id,
        )
        return TokenResponse(
            access_token=token,
            role=user.role,
            country_code=user.country_code,
            company_id=user.company_id,
        )
