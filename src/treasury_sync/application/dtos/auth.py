from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from treasury_sync.domain.value_objects import CountryCode, UserRole


class TokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if "@" not in cleaned:
            raise ValueError("Invalid email address format")
        return cleaned


class TokenResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    access_token: str
    token_type: str = "bearer"
    role: UserRole
    country_code: CountryCode
    company_id: UUID
