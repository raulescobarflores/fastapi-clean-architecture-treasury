from enum import StrEnum


class UserRole(StrEnum):
    ANALYST = "analyst"
    APPROVER = "approver"
    REGIONAL_ADMIN = "regional_admin"
