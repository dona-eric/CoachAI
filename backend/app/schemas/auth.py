import string
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

PASSWORD_RULE = "Le mot de passe doit contenir au moins 8 caractères, une lettre et un chiffre."


def _check_password(value: str) -> str:
    has_letter = any(char in string.ascii_letters for char in value)
    has_digit = any(char in string.digits for char in value)
    if len(value) < 8 or not has_letter or not has_digit:
        raise ValueError(PASSWORD_RULE)
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Le mot de passe ne doit pas dépasser 72 octets.")
    return value


def _normalize_email(value: str) -> str:
    return value.strip().lower()


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    email: EmailStr
    password: str

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Tous les champs sont requis.")
        return value

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)

    _password = field_validator("password")(_check_password)


class RegisterResponse(BaseModel):
    message: str
    userId: str


class EmailRequest(BaseModel):
    email: str = ""

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=1)
    email: str = Field(min_length=1)

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=1)
    email: str = Field(min_length=1)
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)

    _password = field_validator("password")(_check_password)


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class RefreshRequest(BaseModel):
    refresh_token: str


class OAuthSyncRequest(BaseModel):
    """Envoyé par le serveur Next.js après une connexion Google/GitHub réussie."""

    provider: Literal["google", "github"]
    providerAccountId: str = Field(min_length=1)
    email: EmailStr
    emailVerified: bool = False
    name: str | None = None
    image: str | None = None

    @field_validator("email", mode="after")
    @classmethod
    def _email(cls, value: str) -> str:
        return _normalize_email(value)


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    image: str | None = None
    emailVerified: datetime | None = None
    createdAt: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int = Field(description="Durée de validité du jeton d'accès, en secondes")
    user: UserOut
