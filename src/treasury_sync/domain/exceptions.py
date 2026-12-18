class DomainError(Exception):
    """Base exception for all domain-level errors."""

    def __init__(self, message: str, code: str = "DOMAIN_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.code = code


class ValidationError(DomainError):
    """Raised when a domain invariant or value object validation fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="VALIDATION_ERROR")


class AuthenticationError(DomainError):
    """Raised when credentials or tokens are invalid."""

    def __init__(self, message: str = "Invalid authentication credentials") -> None:
        super().__init__(message, code="AUTHENTICATION_ERROR")


class AuthorizationError(DomainError):
    """Raised when an authenticated user lacks role or tenant scope permissions."""

    def __init__(self, message: str = "Insufficient permissions for this action or scope") -> None:
        super().__init__(message, code="AUTHORIZATION_ERROR")


class NotFoundError(DomainError):
    """Raised when an entity does not exist within the caller's tenant scope."""

    def __init__(self, resource: str, resource_id: str) -> None:
        super().__init__(f"{resource} '{resource_id}' not found", code="NOT_FOUND")


class ConflictError(DomainError):
    """Raised on invalid state transitions or concurrent modification conflicts."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="CONFLICT")


class ExternalServiceError(DomainError):
    """Raised when an external integration (ERP or AI provider) fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, code="EXTERNAL_SERVICE_ERROR")
