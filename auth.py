import hashlib
import hmac
import re
import secrets
import time
from typing import ClassVar

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, field_validator

router = APIRouter(prefix="/auth", tags=["auth"])

TOKEN_TTL_SECONDS = 60 * 60
MIN_PASSWORD_LENGTH = 8


class Credentials(BaseModel):
    EMAIL_PATTERN: ClassVar[re.Pattern] = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    email: str
    password: str

    @field_validator("email")
    @classmethod
    def email_must_be_valid(cls, value: str) -> str:
        value = value.strip().lower()
        if not cls.EMAIL_PATTERN.match(value):
            raise ValueError("Invalid email format")
        return value


class RegisterRequest(Credentials):
    @field_validator("password")
    @classmethod
    def password_must_be_strong_enough(cls, value: str) -> str:
        if len(value) < MIN_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
        return value


class UserOut(BaseModel):
    email: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = TOKEN_TTL_SECONDS


# In-memory storage; users and tokens are lost when the server restarts.
_users: dict[str, str] = {}  # email -> "salt$hash" (hex)
_tokens: dict[str, tuple[str, float]] = {}  # token -> (email, expires_at)


def _hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    salt_hex, digest_hex = stored.split("$")
    candidate = _hash_password(password, bytes.fromhex(salt_hex)).split("$")[1]
    return hmac.compare_digest(candidate, digest_hex)


# Used when the email is unknown so login takes similar time either way.
_DUMMY_HASH = _hash_password("dummy-password")

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> str:
    """Dependency: returns the logged-in user's email, or raises 401."""
    unauthorized = HTTPException(
        status_code=401,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if creds is None:
        raise unauthorized
    entry = _tokens.get(creds.credentials)
    if entry is None:
        raise unauthorized
    email, expires_at = entry
    if time.time() > expires_at:
        del _tokens[creds.credentials]
        raise unauthorized
    return email


@router.post("/register", response_model=UserOut, status_code=201)
def register(data: RegisterRequest):
    if data.email in _users:
        raise HTTPException(status_code=409, detail="Email already registered")
    _users[data.email] = _hash_password(data.password)
    return UserOut(email=data.email)


@router.post("/login", response_model=TokenResponse)
def login(data: Credentials):
    stored = _users.get(data.email)
    password_ok = _verify_password(data.password, stored or _DUMMY_HASH)
    if stored is None or not password_ok:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = secrets.token_urlsafe(32)
    _tokens[token] = (data.email, time.time() + TOKEN_TTL_SECONDS)
    return TokenResponse(access_token=token)


@router.post("/logout", status_code=204)
def logout(creds: HTTPAuthorizationCredentials = Depends(bearer_scheme)):
    if creds is not None:
        _tokens.pop(creds.credentials, None)


@router.get("/me", response_model=UserOut)
def me(email: str = Depends(get_current_user)):
    return UserOut(email=email)
